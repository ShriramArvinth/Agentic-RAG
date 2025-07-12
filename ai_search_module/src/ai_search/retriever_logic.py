import os
from pathlib import Path
from typing import List
from llama_index.vector_stores.weaviate import WeaviateVectorStore
import weaviate
from weaviate.classes.init import AdditionalConfig, Timeout
from llama_index.core import VectorStoreIndex
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core.indices.vector_store.retrievers import (
    VectorIndexRetriever,
)
from ai_search.fetch_configs import fetch_data_files_from_gcs
from ai_search.error_logger import (
    Error,
    Info,
    Severity,
    log_error,
    log_info
)
from llama_index.core.schema import BaseNode, NodeWithScore
from ai_search.serialization import serialize_node_custom
import asyncio

class WeaviateConnectionPool:
    """
    Connection pool for Weaviate clients to handle concurrent requests efficiently.
    """
    
    def __init__(self, pool_size: int = 5):
        self.pool_size = pool_size
        self.pool: asyncio.Queue = asyncio.Queue(maxsize=pool_size)
        self.created_connections = 0
        self._lock = asyncio.Lock()
    
    def create_weaviate_client(self):
        """Create and return a new Weaviate client."""
        host = os.getenv("WEAVIATE_HOST")
        port = int(os.getenv("WEAVIATE_PORT"))
        grpc_port = int(os.getenv("WEAVIATE_GRPC_PORT"))
        client = weaviate.use_async_with_local(
            host=host,
            port=port,
            grpc_port=grpc_port,
            additional_config=AdditionalConfig(
                timeout=Timeout(init=30, query=60, insert=120)
            )
        )
        return client
    
    async def initialize_pool(self):
        """Initialize the connection pool with clients."""
        for _ in range(self.pool_size):
            client = self.create_weaviate_client()
            await client.connect()
            await self.pool.put(client)
            self.created_connections += 1
        
        log_info(Info(
            module="retriever_logic",
            message=f"Weaviate connection pool initialized with {self.pool_size} connections"
        ))
    
    async def get_connection(self):
        """Get a connection from the pool."""
        try:
            # Try to get from pool with timeout
            client = await asyncio.wait_for(self.pool.get(), timeout=5.0)
            
            # Check if connection is still valid
            if not client.is_connected():
                await client.connect()
                log_info(Info(
                    module="retriever_logic",
                    message="Reconnected a Weaviate client from pool"
                ))
            
            return client
        
        except asyncio.TimeoutError:
            # Pool is empty, create new connection if under limit
            async with self._lock:
                if self.created_connections < self.pool_size * 2:  # Allow some overflow
                    client = self.create_weaviate_client()
                    await client.connect()
                    self.created_connections += 1
                    log_info(Info(
                        module="retriever_logic",
                        message="Created additional Weaviate connection due to high demand"
                    ))
                    return client
                else:
                    raise Exception("Connection pool exhausted and maximum connections reached")
    
    async def return_connection(self, client):
        """Return a connection to the pool."""
        try:
            if client.is_connected():
                self.pool.put_nowait(client)
            else:
                # Don't return broken connections to pool
                log_info(Info(
                    module="retriever_logic",
                    message="Discarded disconnected client instead of returning to pool"
                ))
        except asyncio.QueueFull:
            # Pool is full, close the extra connection
            await client.close()
            log_info(Info(
                module="retriever_logic",
                message="Closed extra Weaviate connection as pool is full"
            ))
    
    async def close_all(self):
        """Close all connections in the pool."""
        closed_count = 0
        while not self.pool.empty():
            try:
                client = self.pool.get_nowait()
                await client.close()
                closed_count += 1
            except asyncio.QueueEmpty:
                break
        
        log_info(Info(
            module="retriever_logic",
            message=f"Closed {closed_count} connections from Weaviate pool"
        ))


class WeaviateRetriever:
    """
    Handles Weaviate connection pool management and document retrieval operations.
    """
    
    def __init__(self, pool_size: int = 5):
        self.connection_pool = WeaviateConnectionPool(pool_size)
    
    async def initialize_pool(self):
        """Initialize the connection pool."""
        await self.connection_pool.initialize_pool()
    
    async def close_pool(self):
        """Close all connections in the pool."""
        await self.connection_pool.close_all()
    
    async def get_retriever(self, top_k: int, embedding_model: str, collection_name: str, model_dir: str) -> VectorIndexRetriever:
        """
        Create and return a VectorIndexRetriever with a pooled connection.
        """
        client = await self.connection_pool.get_connection()
        
        try:
            vector_store = WeaviateVectorStore(weaviate_client=client, index_name=collection_name)
            model_path = Path(model_dir) / embedding_model
            retriever: VectorIndexRetriever = VectorStoreIndex.from_vector_store(
                vector_store,
                embed_model=HuggingFaceEmbedding(str(model_path))
            ).as_retriever()
            retriever.similarity_top_k = top_k
            
            # Store client reference for later return to pool
            retriever._pooled_client = client
            retriever._connection_pool = self.connection_pool
            
            return retriever

        except Exception as e:
            # Return connection to pool on error
            await self.connection_pool.return_connection(client)
            log_error(
                Error(
                    module="retrieve_error_creating_retriever",
                    code=101,
                    description=f"Error creating retriever: {str(e)}",
                    exception=e
                ),
                Severity.ERROR
            )
            raise Exception(f"Error creating retriever: {str(e)}")

    # Keep backward compatibility methods for existing code
    @property
    def weaviate_client(self):
        """Backward compatibility property - returns a dummy object with is_connected method."""
        class DummyClient:
            def is_connected(self):
                return True
        return DummyClient()
    
    async def initialize_client(self):
        """Backward compatibility method - delegates to pool initialization."""
        await self.initialize_pool()
    
    async def close_client(self):
        """Backward compatibility method - delegates to pool closing."""
        await self.close_pool()


def fetch_service_specific_configs(
    service_specific_configs: dict,
    config_names: list[str],
    bucket_name: str,
    directory_name: str = ""
) -> list[str]:
    """
    Fetch service-specific configurations from GCS or inline values.
    """
    results = []
    file_paths_in_bucket = []

    # first pass: separate inline vs file, preserve order
    for name in config_names:
        cfg = next((c for c in service_specific_configs if c["name"] == name), None)
        if cfg is None:
            raise ValueError(f"Config '{name}' not found in service_specific_configs")
        cfg_type = cfg.get("type")
        if cfg_type == "inline":
            results.append(cfg["value"])
        elif cfg_type == "file":
            file_paths_in_bucket.append(cfg["value"])
            results.append(None)
        else:
            raise ValueError(f"Unknown config type '{cfg_type}' for '{name}'")

    fetched_files = []
    if file_paths_in_bucket:
        fetched_files = fetch_data_files_from_gcs(
            bucket_name=bucket_name,
            directory_name=directory_name,
            file_paths_in_bucket=file_paths_in_bucket,
        )

    # second pass: fill in file results in original order
    file_idx = 0
    for i, val in enumerate(results):
        if val is None:
            results[i] = fetched_files[file_idx]
            file_idx += 1

    return results


def process_nodes(nodes: List[BaseNode], bias: int) -> List[BaseNode]:
    """
    Truncate or prune `nodes` based on a per-query token bias (tokens ≈ 4 chars).
    """
    processed_nodes: List[BaseNode] = []
    total_chars = 0
    char_limit = bias * 4
    sentence_endings = ['.', '!', '?']

    for node in nodes:
        if total_chars >= char_limit:
            break
        content = node.get_content()
        remaining = char_limit - total_chars
        if len(content) <= remaining:
            processed_nodes.append(node)
            total_chars += len(content)
        else:
            chunk = content[:remaining]
            def find_end(text, idx):
                for i in range(idx, len(text)):
                    if text[i] in sentence_endings and (i == len(text)-1 or text[i+1].isspace()):
                        return text[:i+1]
                return text
            if content[remaining-1] in sentence_endings if remaining>0 else False:
                truncated = chunk
            else:
                truncated = find_end(content, remaining)
            node.set_content(truncated)
            processed_nodes.append(node)
            total_chars += len(truncated)
    return processed_nodes


async def multi_stage_retrieve(
    query_items: List,  # list of items with .query and .bias
    retriever: VectorIndexRetriever,
) -> List[tuple[str, List[dict]]]:
    """
    For each query item, run retrieval → processing → serialization as one unit, in parallel.
    Returns a list of (query, serialized_nodes) tuples.
    """
    async def handle_item(qi) -> tuple[str, List[dict]]:
        try:
            # retrieval
            ret_results: List[NodeWithScore] = await retriever.aretrieve(qi.query)

            # ret_results -> nodes
            nodes = [nws.node for nws in ret_results]
            pruned = await asyncio.to_thread(process_nodes, nodes, qi.bias)
            kept_ids = {node.node_id for node in pruned}
            # nodes -> ret_results 
            filtered_nws: List[NodeWithScore] = [nws for nws in ret_results if nws.node.node_id in kept_ids]

            serialized = await asyncio.to_thread(
                lambda scs: [serialize_node_custom(nw) for nw in scs],
                filtered_nws
            )

            return qi.query, serialized

        except Exception as e:
            log_error(
                Error(
                    module="multi_stage_retrieve_handle_item",
                    code=102,
                    description=f"Error processing query item '{qi.query}': {str(e)}",
                    exception=e
                ),
                Severity.ERROR
            )
            raise Exception(f"Error processing query item '{qi.query}': {str(e)}")

    try:
        results: List[tuple[str, List[dict]]] = []
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(handle_item(qi)) for qi in query_items]
        for task in tasks:
            results.append(task.result())
        return results

    except Exception as e:
        log_error(
            Error(
                module="multi_stage_retrieve",
                code=103,
                description=f"Error in multi-stage retrieval: {str(e)}",
                exception=e
            ),
            Severity.ERROR
        )
        raise Exception(f"Error in multi-stage retrieval: {str(e)}")
