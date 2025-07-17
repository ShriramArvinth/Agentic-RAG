import os
from typing import List
from llama_index.vector_stores.weaviate import WeaviateVectorStore
import weaviate
from weaviate.classes.init import AdditionalConfig, Timeout
from llama_index.core import VectorStoreIndex
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core.indices.vector_store.retrievers import (
    VectorIndexRetriever,
)
from shared_kernel.fetch_configs import fetch_data_files_from_gcs
from shared_kernel.error_logger import (
    Error,
    Info,
    Severity,
    log_error,
    log_info
)
from shared_kernel.singleton_store import singleton_file_contents
from .utils import log_start, log_end
from llama_index.core.schema import BaseNode, NodeWithScore
from ai_search.serialization import serialize_node_custom
from ai_search.embedding_manager import embedding_manager
import asyncio

class WeaviateRetriever:
    """
    Handles Weaviate client management and document retrieval operations.
    """
    
    def __init__(self):
        self.weaviate_client = None
    
    def create_weaviate_client(self):
        """Create and return a Weaviate client."""
        host = os.getenv("WEAVIATE_HOST")
        port = int(os.getenv("WEAVIATE_PORT"))
        grpc_port = int(os.getenv("WEAVIATE_GRPC_PORT"))
        client = weaviate.use_async_with_custom(
            http_host=host,
            http_port=port,
            http_secure=False,
            grpc_host=host,
            grpc_port=grpc_port,
            grpc_secure=False,
            additional_config=AdditionalConfig(
                timeout=Timeout(init=30, query=60, insert=120)
            )
        )

        return client
    
    async def initialize_client(self):
        """Initialize and connect the Weaviate client."""
        self.weaviate_client = self.create_weaviate_client()
        await self.weaviate_client.connect()
        log_info(Info(
            module="retriever_logic",
            message="Weaviate client initialized and connected successfully"
        ))
    
    async def close_client(self):
        """Close the Weaviate client connection."""
        if self.weaviate_client:
            await self.weaviate_client.close()
            log_info(Info(
                module="retriever_logic",
                message="Weaviate client connection closed successfully"
            ))
    
    async def get_retriever(self, top_k: int, embedding_model: str, collection_name: str, model_dir: str) -> VectorIndexRetriever:
        """
        Create and return a VectorIndexRetriever configured with the specified parameters.
        Uses cached embedding models for performance optimization.
        
        Args:
            top_k: Number of top results to retrieve
            embedding_model: Name of the embedding model
            collection_name: Weaviate collection name
            model_dir: Path to the directory containing embedding models
            
        Returns:
            VectorIndexRetriever: Configured retriever with cached embedding model
        """
        if self.weaviate_client is None:
            log_error(
                Error(
                    module="retrieve_get_retriever",
                    code=100,
                    description="Weaviate client not initialized",
                    exception=Exception("Weaviate client not initialized")
                ),
                Severity.ERROR
            )
            raise Exception("Weaviate client not initialized")
        
        try:
            vector_store = WeaviateVectorStore(weaviate_client=self.weaviate_client, index_name=collection_name)
            
            # Get cached embedding model instead of creating new one
            log_start("ai_search_module", "get the embedding model")
            cached_embedding_model: HuggingFaceEmbedding = await embedding_manager.get_embedding_model(embedding_model, model_dir)
            log_end("ai_search_module", "Successfully retrieved the embedding model")

            retriever: VectorIndexRetriever = VectorStoreIndex.from_vector_store(
                vector_store,
                embed_model=cached_embedding_model
            ).as_retriever()
            retriever.similarity_top_k = top_k
            
            log_info(Info(
                module="retrieve_get_retriever",
                message=f"Retriever created with cached embedding model: {embedding_model}"
            ))
            
            return retriever

        except Exception as e:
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


def fetch_service_specific_configs(service_specific_configs: dict, config_names: list[str], bucket_name: str, directory_name: str = "") -> list[str]:
    results = []
    file_paths_in_bucket = []
    dict_key = f"{bucket_name}/{directory_name}" if directory_name else bucket_name

    # first pass: separate inline vs file, preserve order
    for name in config_names:
        cfg = next((c for c in service_specific_configs if c["name"] == name), None)
        if cfg is None:
            raise ValueError(f"Config '{name}' not found in service_specific_configs")
        cfg_type = cfg.get("type")
        if cfg_type == "inline":
            results.append(cfg["value"])
        elif cfg_type == "file":
            # Check if file content is already cached in singleton_file_contents
            file_key = f"{dict_key}/{cfg['value']}"
            if file_key in singleton_file_contents:
                results.append(singleton_file_contents[file_key])
            else:
                file_paths_in_bucket.append(cfg["value"])
                results.append(None)
        else:
            raise ValueError(f"Unknown config type '{cfg_type}' for '{name}'")

    # fetch all file-type configs at once (only those not cached)
    if file_paths_in_bucket:
        fetched_files = fetch_data_files_from_gcs(
            bucket_name=bucket_name,
            directory_name=directory_name,
            file_paths_in_bucket=file_paths_in_bucket
        )
    else:
        fetched_files = []

    # second pass: fill in file results in original order and update cache
    file_idx = 0
    for i, val in enumerate(results):
        if val is None:
            file_name = file_paths_in_bucket[file_idx]
            file_key = f"{dict_key}/{file_name}"
            results[i] = fetched_files[file_idx]
            singleton_file_contents[file_key] = fetched_files[file_idx]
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
