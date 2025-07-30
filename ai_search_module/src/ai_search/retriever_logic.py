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
from shared_kernel.error_logger import (
    Error,
    Info,
    Severity,
    log_error,
    log_info,
    log_debug,
    Debug,
    create_default_trace
)

from llama_index.core.schema import BaseNode, NodeWithScore
from ai_search.serialization import serialize_node_custom
from shared_kernel.model_manager import embedding_manager
from shared_kernel.utils import execution_time_info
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
    
    async def initialize_client(self, trace=None):
        """Initialize and connect the Weaviate client."""
        if trace is None:
            trace = create_default_trace()
        self.weaviate_client = self.create_weaviate_client()
        await self.weaviate_client.connect()
        log_info(trace, Info(
            module="retriever_logic",
            message="Weaviate client initialized and connected successfully"
        ))
    
    async def close_client(self, trace=None):
        """Close the Weaviate client connection."""
        if trace is None:
            trace = create_default_trace()
        if self.weaviate_client:
            await self.weaviate_client.close()
            log_info(trace, Info(
                module="retriever_logic",
                message="Weaviate client connection closed successfully"
            ))
    
    async def get_retriever(self, top_k: int, embedding_model: str, collection_name: str, model_dir: str, trace=None) -> VectorIndexRetriever:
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
        try:
            if trace is None:
                trace = create_default_trace()
            if self.weaviate_client is None:
                raise Exception("The weaviate client was not initialized. Please call initialize_client() before using this method.")
            vector_store = WeaviateVectorStore(weaviate_client=self.weaviate_client, index_name=collection_name)
            
            # Get cached embedding model instead of creating new one
            log_debug(trace, Debug(
                module="ai_search_module",
                message=execution_time_info(
                    function_name="get_retriever",
                    description="get the embedding model",
                    status="START"
                )
            ))
            cached_embedding_model: HuggingFaceEmbedding = await embedding_manager.get_embedding_model(embedding_model, model_dir)
            log_debug(trace, Debug(
                module="ai_search_module",
                message=execution_time_info(
                    function_name="get_retriever",
                    description="Successfully retrieved the embedding model",
                    status="END"
                )
            ))

            retriever: VectorIndexRetriever = VectorStoreIndex.from_vector_store(
                vector_store,
                embed_model=cached_embedding_model
            ).as_retriever()
            retriever.similarity_top_k = top_k
            
            log_info(trace, Info(
                module="retrieve_get_retriever",
                message=f"Retriever created with cached embedding model: {embedding_model}"
            ))
            
            return retriever

        except Exception as e:
            if trace is None:
                trace = create_default_trace()
            error_code = 100 if "weaviate client was not initialized" in str(e) else 101
            log_error(trace,
                Error(
                    module="retrieve_error_creating_retriever",
                    code=error_code,
                    description=f"Error creating retriever: {str(e)}",
                    exception=e
                ),
                Severity.ERROR
            )
            raise Exception(f"Error creating retriever: {str(e)}")


def find_sentence_end(text: str, start_idx: int, sentence_endings: List[str]) -> str:
    """Find the next sentence ending in the text starting from start_idx."""
    for i in range(start_idx, len(text)):
        if text[i] in sentence_endings and (i == len(text)-1 or text[i+1].isspace()):
            return text[:i+1]
    return text

def truncate_content(content: str, remaining: int, sentence_endings: List[str]) -> str:
    """Truncate content to the nearest sentence ending within remaining characters."""
    chunk = content[:remaining]
    if remaining > 0 and content[remaining-1] in sentence_endings:
        return chunk
    return find_sentence_end(content, remaining, sentence_endings)

def process_nodes(nodes: List[BaseNode], max_context_words: int) -> List[BaseNode]:
    """
    Truncate or prune `nodes` based on a per-query token max_context_words (tokens ≈ 4 chars).
    """
    processed_nodes: List[BaseNode] = []
    total_chars = 0
    char_limit = max_context_words * 4
    sentence_endings = ['.', '!', '?']

    for node in nodes:
        if total_chars >= char_limit:
            break
            
        content = node.get_content()
        remaining = char_limit - total_chars
        
        if len(content) <= remaining:
            processed_nodes.append(node)
            total_chars += len(content)
            continue
            
        truncated = truncate_content(content, remaining, sentence_endings)
        node.set_content(truncated)
        processed_nodes.append(node)
        total_chars += len(truncated)
        
    return processed_nodes


async def multi_stage_retrieve(
    query_items: List,  # list of items with .query, .max_context_words, .top_k, .collection_name, .embedding_model
    weaviate_retriever,  # WeaviateRetriever instance
    model_dir: str,
    trace=None
) -> List[tuple[str, List[dict]]]:
    """
    For each query item, create its own retriever and run retrieval → processing → serialization as one unit, in parallel.
    Returns a list of (query, serialized_nodes) tuples.
    """
    if trace is None:
        trace = create_default_trace()
    
    async def handle_item(qi) -> tuple[str, List[dict]]:
        try:
            # Create retriever specific to this query item
            retriever: VectorIndexRetriever = await weaviate_retriever.get_retriever(
                top_k=qi.top_k,
                embedding_model=qi.embedding_model,
                collection_name=qi.collection_name,
                model_dir=model_dir,
                trace=trace
            )
            
            # retrieval
            ret_results: List[NodeWithScore] = await retriever.aretrieve(qi.query)

            # ret_results -> nodes
            nodes = [nws.node for nws in ret_results]
            pruned = await asyncio.to_thread(process_nodes, nodes, qi.max_context_words)
            kept_ids = {node.node_id for node in pruned}
            # nodes -> ret_results 
            filtered_nws: List[NodeWithScore] = [nws for nws in ret_results if nws.node.node_id in kept_ids]

            serialized = await asyncio.to_thread(
                lambda scs: [serialize_node_custom(nw) for nw in scs],
                filtered_nws
            )

            return qi.query, serialized

        except Exception as e:
            log_error(trace,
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
        log_error(trace,
            Error(
                module="multi_stage_retrieve",
                code=103,
                description=f"Error in multi-stage retrieval: {str(e)}",
                exception=e
            ),
            Severity.ERROR
        )
        raise Exception(f"Error in multi-stage retrieval: {str(e)}")
