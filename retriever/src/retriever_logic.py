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


def process_chunks_by_type(chunks: List[str], query_type: str, chunk_token_bias: dict) -> List[str]:
    """
    Process chunks based on query type using chunk token bias configuration.
    Cuts off chunks based on the global token bias value and rounds forward to nearest sentence end.
    """
    # Get the token bias for this query type
    token_limit = chunk_token_bias.get(query_type)
    
    # If no bias found for this query type, return chunks as-is
    if token_limit is None:
        return chunks
    
    processed_chunks = []
    total_chars_used = 0
    # Convert token limit to character limit (rough estimation: 1 token ≈ 4 characters)
    global_char_limit = int(token_limit * 4)
    
    for chunk in chunks:
        # Check if we've already reached the global limit
        if total_chars_used >= global_char_limit:
            break
            
        # Calculate remaining character budget
        remaining_chars = global_char_limit - total_chars_used
        
        # If entire chunk fits within remaining budget, add it as-is
        if len(chunk) <= remaining_chars:
            processed_chunks.append(chunk)
            total_chars_used += len(chunk)
            continue
        
        # Chunk needs to be truncated to fit remaining budget
        truncated = chunk[:remaining_chars]
        
        # Check if truncation point is at a sentence ending
        sentence_endings = ['.', '!', '?']
        
        # Check if we're at the end of the chunk or if the character at truncation point is a sentence ending
        if remaining_chars >= len(chunk):
            # We're at or beyond the end of the chunk, keep the whole chunk
            processed_chunk = chunk
        elif remaining_chars > 0 and chunk[remaining_chars - 1] in sentence_endings:
            # Check if it's a proper sentence ending (followed by space or end of string)
            if remaining_chars == len(chunk) or chunk[remaining_chars].isspace():
                # Truncation is at a sentence ending, keep the truncated portion
                processed_chunk = truncated
            else:
                # Not a proper sentence ending, search forward
                processed_chunk = _search_forward_for_sentence_end(chunk, remaining_chars, sentence_endings)
        else:
            # Truncation is not at a sentence ending, search forward
            processed_chunk = _search_forward_for_sentence_end(chunk, remaining_chars, sentence_endings)
        
        processed_chunks.append(processed_chunk)
        total_chars_used += len(processed_chunk)
        
        # If we've reached or exceeded the limit after processing this chunk, stop
        if total_chars_used >= global_char_limit:
            break
    
    return processed_chunks


def _search_forward_for_sentence_end(chunk: str, start_pos: int, sentence_endings: list) -> str:
    """
    Search forward from start_pos to find the next sentence ending.
    Returns the chunk cut at the sentence ending, or the whole chunk if we reach the end.
    """
    for i in range(start_pos, len(chunk)):
        if chunk[i] in sentence_endings:
            # Check if it's a proper sentence ending (followed by space or end of string)
            if i == len(chunk) - 1 or chunk[i + 1].isspace():
                return chunk[:i + 1]
    
    # If no sentence ending found and we've reached the end, return the whole chunk
    return chunk


async def retrieve_chunks_for_query(query: str, query_type: str, retriever: VectorIndexRetriever, chunk_token_bias: dict) -> tuple[str, str, List[str]]:
    """
    Retrieve and process chunks for a single query.
    
    Returns:
        tuple: (query, query_type, processed_chunks)
    """
    nodes = await retriever.aretrieve(query)
    chunks = [node.get_content() for node in nodes]
    
    # Process chunks based on query type
    processed_chunks = process_chunks_by_type(chunks, query_type, chunk_token_bias)
    
    log_info(Info(
        module="retriever_logic",
        message=f"Successfully retrieved and processed {len(processed_chunks)} chunks for query type '{query_type}'"
    ))
    
    return query, query_type, processed_chunks
