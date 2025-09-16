from .shared_types import State, message_item 
from typing import List
from sentence_transformers import CrossEncoder
from shared_kernel.utils import execution_time_info
from shared_kernel.error_logger import log_info, Info, log_debug, Debug
from shared_kernel import ensure_trace
from pathlib import Path
from shared_kernel.model_manager import encoder_manager



# Thread-safe model loader with async lock
import asyncio
_model = None
_model_lock = asyncio.Lock()

async def load_cross_encoder_model(trace):
    global _model
    if _model is None:
        async with _model_lock:
            if _model is None:  # Double-check pattern
                log_debug(trace, Debug(
                    module="rerank_chunks_node",
                    message=execution_time_info(
                        function_name="load_cross_encoder_model",
                        description="Loading cross-encoder model from encoder_manager",
                        status="START"
                    )
                ))
                model_name = "cross-encoder-ms-marco-MiniLM-L-6-v2"
                model_dir = str(Path(__file__).parent.parent.parent / 'models')
                _model = await encoder_manager.get_encoder_model(model_name, model_dir)
                log_debug(trace, Debug(
                    module="rerank_chunks_node",
                    message=execution_time_info(
                        function_name="load_cross_encoder_model",
                        description="Cross-encoder model loaded from encoder_manager",
                        status="END"
                    )
                ))
    return _model


async def rerank_chunks_node(state: State):
    """
    Reranks chunks based on relevance to the query using a cross-encoder model.
    Takes chunks from the combiner and returns reranked chunks.
    """
    trace = ensure_trace(state.get("trace"), "rerank_chunks_node")
    # Get the chunks from the combiner node
    all_chunks_message = next((msg for msg in state["messages"] if msg.type == "all_chunks"), None)
    if not all_chunks_message:
        raise ValueError("All chunks message not found in state.")
    
    chunks = all_chunks_message.content["chunks"]
    
    # Get the user query from state
    user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
    if not user_input_message:
        raise ValueError("User input query not found in state.")
    
    query = user_input_message.content["query"]
    
    # Ensure the model is loaded
    await load_cross_encoder_model(trace)

    # Rerank the chunks based on relevance to the query
    log_debug(trace, Debug(
        module="rerank_chunks_node",
        message=execution_time_info(
            function_name="rerank_chunks",
            description="Reranking chunks started",
            status="START"
        )
    ))
    reranked_chunks = rerank_chunks(query, chunks, _model)
    log_debug(trace, Debug(
        module="rerank_chunks_node",
        message=execution_time_info(
            function_name="rerank_chunks",
            description="Reranking chunks completed",
            status="END"
        )
    ))

    return {
        "messages": [
            message_item(
                type="reranked_chunks",
                content={"chunks": reranked_chunks}
            )
        ]
    }

def rerank_chunks(query: str, chunks: List[str], model: CrossEncoder, top_k: int = 3) -> List[str]:
    """
    Reranks chunks based on relevance to the query using a cross-encoder model.
    
    Args:
        query: User's question
        chunks: List of formatted chunks to rerank
        model: CrossEncoder model for scoring
        top_k: Number of top chunks to return
    
    Returns:
        List of reranked chunks (top_k most relevant)
    """
    if not chunks:
        return []
    
    # Create input pairs (query, chunk)
    pairs = [(query, chunk) for chunk in chunks]

    # Get relevance scores from cross-encoder
    scores = model.predict(pairs)

    # Combine chunks and scores
    scored_chunks = list(zip(chunks, scores))

    # Sort by score in descending order
    ranked = sorted(scored_chunks, key=lambda x: x[1], reverse=True)

    # Return top_k chunks (without scores)
    return [chunk for chunk, score in ranked[:top_k]]
