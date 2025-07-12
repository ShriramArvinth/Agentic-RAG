import os
from pathlib import Path
from typing import List, Dict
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

class PooledVectorIndexRetriever:
    """
    Wrapper for VectorIndexRetriever that properly manages connection pool resources.
    """
    
    def __init__(self, retriever: VectorIndexRetriever, connection_data: dict, connection_pool):
        self.retriever = retriever
        self._pooled_connection_data = connection_data
        self._connection_pool = connection_pool
    
    async def aretrieve(self, query: str):
        """Delegate retrieval to the underlying retriever."""
        return await self.retriever.aretrieve(query)
    
    def __getattr__(self, name):
        """Delegate other attributes to the underlying retriever."""
        return getattr(self.retriever, name)
    
    async def __aenter__(self):
        """Context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - automatically return connection to pool."""
        if self._connection_pool and self._pooled_connection_data:
            await self._connection_pool.return_connection(self._pooled_connection_data)

class WeaviateConnectionPool:
    """
    Connection pool for Weaviate clients that supports concurrent requests per connection.
    """
    
    def __init__(self, pool_size: int = 5, max_concurrent_per_connection: int = 10):
        self.pool_size = pool_size
        self.max_concurrent_per_connection = max_concurrent_per_connection
        self.connections: List[dict] = []  # List of {client, semaphore, stats}
        self.round_robin_index = 0
        self._lock = asyncio.Lock()
        self.total_requests = 0
        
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
        for i in range(self.pool_size):
            client = self.create_weaviate_client()
            await client.connect()
            
            # Each connection gets a semaphore to limit concurrent requests
            connection_info = {
                'client': client,
                'semaphore': asyncio.Semaphore(self.max_concurrent_per_connection),
                'active_requests': 0,
                'total_requests': 0,
                'connection_id': i
            }
            self.connections.append(connection_info)
        
        log_info(Info(
            module="retriever_logic",
            message=f"Weaviate connection pool initialized with {self.pool_size} connections, {self.max_concurrent_per_connection} concurrent requests per connection"
        ))
    
    async def get_connection(self):
        """Get a connection that can handle concurrent requests."""
        # Use round-robin to distribute load across connections
        async with self._lock:
            self.total_requests += 1
            selected_index = self.round_robin_index % len(self.connections)
            self.round_robin_index += 1
            
        connection_info = self.connections[selected_index]
        
        # Acquire semaphore for this connection (limits concurrent requests per connection)
        await connection_info['semaphore'].acquire()
        
        # Check if connection is still valid
        client = connection_info['client']
        if not client.is_connected():
            await client.connect()
            log_info(Info(
                module="retriever_logic",
                message=f"Reconnected Weaviate client {connection_info['connection_id']}"
            ))
        
        # Update statistics
        connection_info['active_requests'] += 1
        connection_info['total_requests'] += 1
        
        log_info(Info(
            module="retriever_logic",
            message=f"Using connection {selected_index}, active requests: {connection_info['active_requests']}/{self.max_concurrent_per_connection}"
        ))
        
        # Return both client and connection info for proper cleanup
        return {
            'client': client,
            'connection_info': connection_info
        }
    
    async def return_connection(self, connection_data):
        """Return a connection to the pool (release semaphore)."""
        if not connection_data or 'connection_info' not in connection_data:
            return
            
        connection_info = connection_data['connection_info']
        
        # Update statistics
        connection_info['active_requests'] -= 1
        
        # Release semaphore to allow another request to use this connection
        connection_info['semaphore'].release()
        
        log_info(Info(
            module="retriever_logic",
            message=f"Released connection {connection_info['connection_id']}, active requests: {connection_info['active_requests']}/{self.max_concurrent_per_connection}"
        ))
    
    async def close_all(self):
        """Close all connections in the pool."""
        async with self._lock:
            closed_count = 0
            
            for connection_info in self.connections:
                client = connection_info['client']
                if client:
                    await client.close()
                    closed_count += 1
            
            log_info(Info(
                module="retriever_logic",
                message=f"Closed {closed_count} connections from Weaviate pool"
            ))
            
            # Clear connections list
            self.connections.clear()
    
    def get_pool_stats(self) -> dict:
        """Get current pool statistics for monitoring."""
        total_active = sum(conn['active_requests'] for conn in self.connections)
        total_handled = sum(conn['total_requests'] for conn in self.connections)
        
        connection_stats = []
        for i, conn in enumerate(self.connections):
            connection_stats.append({
                'connection_id': i,
                'active_requests': conn['active_requests'],
                'total_requests': conn['total_requests'],
                'available_slots': self.max_concurrent_per_connection - conn['active_requests']
            })
        
        return {
            "pool_size": self.pool_size,
            "max_concurrent_per_connection": self.max_concurrent_per_connection,
            "max_total_concurrent": self.pool_size * self.max_concurrent_per_connection,
            "total_active_requests": total_active,
            "total_requests_handled": total_handled,
            "total_available_slots": (self.pool_size * self.max_concurrent_per_connection) - total_active,
            "connection_details": connection_stats
        }


class WeaviateRetriever:
    """
    Handles Weaviate connection pool management and document retrieval operations.
    """
    
    def __init__(self, pool_size: int = 5, max_concurrent_per_connection: int = 10):
        self.connection_pool = WeaviateConnectionPool(pool_size, max_concurrent_per_connection)
    
    async def initialize_pool(self):
        """Initialize the connection pool."""
        await self.connection_pool.initialize_pool()
    
    async def close_pool(self):
        """Close all connections in the pool."""
        await self.connection_pool.close_all()
    
    async def get_retriever(self, top_k: int, embedding_model: str, collection_name: str, model_dir: str) -> PooledVectorIndexRetriever:
        """
        Create and return a PooledVectorIndexRetriever with a pooled connection.
        """
        connection_data = await self.connection_pool.get_connection()
        client = connection_data['client']
        
        try:
            vector_store = WeaviateVectorStore(weaviate_client=client, index_name=collection_name)
            model_path = Path(model_dir) / embedding_model
            retriever: VectorIndexRetriever = VectorStoreIndex.from_vector_store(
                vector_store,
                embed_model=HuggingFaceEmbedding(str(model_path))
            ).as_retriever()
            retriever.similarity_top_k = top_k
            
            # Return wrapped retriever with proper connection management
            return PooledVectorIndexRetriever(retriever, connection_data, self.connection_pool)

        except Exception as e:
            # Return connection to pool on error
            await self.connection_pool.return_connection(connection_data)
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
    retriever: PooledVectorIndexRetriever,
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
