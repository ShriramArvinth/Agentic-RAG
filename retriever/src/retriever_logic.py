import json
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
from fetch_configs import fetch_initial_config, fetch_data_files_from_gcs
from error_logger import (
    Error,
    Info,
    Severity,
    log_error,
    log_info
)
from llama_index.core.schema import BaseNode, NodeWithScore
from serialization import serialize_node_custom
import asyncio
from collections import Counter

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
        client = weaviate.use_async_with_local(
            host=host,
            port=port,
            grpc_port=grpc_port,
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
    
    def close_client(self):
        """Close the Weaviate client connection."""
        if self.weaviate_client:
            self.weaviate_client.close()
            log_info(Info(
                module="retriever_logic",
                message="Weaviate client connection closed successfully"
            ))
    
    def get_retriever(self, top_k: int, embedding_model: str, collection_name: str) -> VectorIndexRetriever:
        """
        Create and return a VectorIndexRetriever configured with the specified parameters.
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
            retriever: VectorIndexRetriever = VectorStoreIndex.from_vector_store(
                vector_store,
                embed_model=HuggingFaceEmbedding(f'../models/{embedding_model}/')
            ).as_retriever()
            retriever.similarity_top_k = top_k
            
            log_info(Info(
                module="retriever_logic",
                message=f"Retriever created successfully for collection '{collection_name}' with top_k={top_k}"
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

    # fetch all file-type configs at once
    fetched_files = fetch_data_files_from_gcs(
        bucket_name=bucket_name,
        directory_name=directory_name,
        file_paths_in_bucket=file_paths_in_bucket
    )

    # second pass: fill in file results in original order
    file_idx = 0
    for i, val in enumerate(results):
        if val is None:
            results[i] = fetched_files[file_idx]
            file_idx += 1

    return results


def process_nodes_by_type(nodes: List[BaseNode], query_type: str, chunk_token_bias: dict) -> List[BaseNode]:
    """
    Process nodes based on query type using chunk token bias configuration.
    """
    # Retrieve token limit for this query type
    token_limit = chunk_token_bias.get(query_type)
    if token_limit is None:
        # If no bias configured, return original nodes unchanged
        return nodes

    # Prepare to collect processed nodes and track character usage
    processed_nodes: List[BaseNode] = []
    total_chars_used = 0  # characters used so far
    # Convert token limit to approximate character budget (1 token ≈ 4 chars)
    global_char_limit = int(token_limit * 4)
    # Define punctuation marks for sentence boundary detection
    sentence_endings = ['.', '!', '?']

    for node in nodes:
        # Stop processing if global character budget is exhausted
        if total_chars_used >= global_char_limit:
            break
        # Extract the text content of the node
        content = node.get_content()
        # Compute remaining character allowance
        remaining_chars = global_char_limit - total_chars_used
        if len(content) <= remaining_chars:
            # Content fits entirely; include node as-is
            processed_nodes.append(node)
            total_chars_used += len(content)
        else:
            # Truncate content to fit remaining budget
            truncated = content[:remaining_chars]
            # find sentence end forward
            def find_end(text, start):
                # Locate nearest sentence ending after truncation point
                for i in range(start, len(text)):
                    if text[i] in sentence_endings and (i == len(text)-1 or text[i+1].isspace()):
                        return text[:i+1]
                return text
            if remaining_chars > 0 and (remaining_chars >= len(content) or content[remaining_chars-1] in sentence_endings and (remaining_chars == len(content) or content[remaining_chars].isspace())):
                # Truncation point is clean; no further adjustment
                processed_chunk = truncated
            else:
                # Extend truncated text to complete the sentence boundary
                processed_chunk = find_end(content, remaining_chars)
            # Update node with processed content and track usage
            node.set_content(processed_chunk)
            processed_nodes.append(node)
            total_chars_used += len(processed_chunk)
    return processed_nodes


async def multi_stage_retrieve(
    query_items: List[BaseNode],
    retriever: VectorIndexRetriever,
    chunk_token_bias: dict
) -> List[tuple[str, str, List[dict]]]:
    """
    1. Fetch raw NodeWithScore lists in parallel.
    2. Deduplicate nodes across all query types by ID.
    3. Process each type's BaseNodes in parallel.
    4. Serialize processed NodeWithScore lists in parallel.
    """
    # Stage 1: Raw retrieval
    raw_tasks: List[tuple] = []
    async with asyncio.TaskGroup() as group:
        for qi in query_items:
            task = group.create_task(retriever.aretrieve(qi.query))
            raw_tasks.append((qi, task))

    # Group by query type
    raw_by_type: dict[str, List[NodeWithScore]] = {}
    for qi, task in raw_tasks:
        results = task.result()
        raw_by_type.setdefault(qi.type, []).extend(results)

    # Stage 2: Deduplication across types
    all_node_ids = [nws.node.node_id for lst in raw_by_type.values() for nws in lst]
    duplicate_ids = {nid for nid, count in Counter(all_node_ids).items() if count > 1}
    # Remove duplicates immediately
    for typ, lst in raw_by_type.items():
        raw_by_type[typ] = [nws for nws in lst if nws.node.node_id not in duplicate_ids]

    # Stage 3: Processing - prune out nodes that exceed token limits
    process_tasks: List[tuple] = []
    async with asyncio.TaskGroup() as group2:
        for qi in query_items:
            node_scores = raw_by_type.get(qi.type, [])
            base_nodes = [nws.node for nws in node_scores]
            task = group2.create_task(
                asyncio.to_thread(process_nodes_by_type, base_nodes, qi.type, chunk_token_bias)
            )
            process_tasks.append((qi, node_scores, task))

    processed_results: List[tuple] = []
    for qi, node_scores, task in process_tasks:
        processed_nodes = task.result()
        processed_results.append((qi, node_scores, processed_nodes))

    # Stage 4: Serialization
    serialize_tasks: List[tuple] = []
    async with asyncio.TaskGroup() as group3:
        for qi, node_scores, processed in processed_results:
            proc_ids = {node.node_id for node in processed}
            filtered_scores = [nws for nws in node_scores if nws.node.node_id in proc_ids]
            task = group3.create_task(
                asyncio.to_thread(
                    lambda scores: [serialize_node_custom(nws) for nws in scores],
                    filtered_scores
                )
            )
            serialize_tasks.append((qi, task))

    final_results: List[tuple] = []
    for qi, task in serialize_tasks:
        serialized_nodes = task.result()
        final_results.append((qi.query, qi.type, serialized_nodes))
    return final_results
