from pathlib import Path
from typing_extensions import TypedDict
from shared_kernel.error_logger import log_error, Severity, Error, log_info, Info, log_debug, Debug
from shared_kernel import ensure_trace
from typing import Dict, Any, List
from llama_index.core.schema import ImageNode, IndexNode, TextNode, NodeWithScore
from ai_search.retrieve import AiSearch, QueryRequest, QueryItem  # Import AiSearch, QueryRequest, QueryItem for clarity
from shared_kernel.utils import execution_time_info


class ContextGetterInput(TypedDict, total=False):
    input_string: str
    prune_bias: int
    productSpecialtyKey: str
    ai_search_instance: AiSearch


def deserialize_node_custom(serialized_object: Dict[str, Any]) -> NodeWithScore:
    # reconstruct NodeWithScore from serialized JSON
    score = serialized_object.get("score")
    node_payload = serialized_object.get("node", {})
    metadata = node_payload.get("metadata", {})
    text = metadata.get("text")
    node_json = metadata.get("_node_content")
    node_type = metadata.get("_node_type")
    if node_json is None:
        raise ValueError("Node content not found in metadata dict.")
    if node_type == IndexNode.class_name():
        reconstructed_node = IndexNode.from_json(node_json)
    elif node_type == ImageNode.class_name():
        reconstructed_node = ImageNode.from_json(node_json)
    else:
        reconstructed_node = TextNode.from_json(node_json)
    if text is not None:
        reconstructed_node.set_content(text)
    reconstructed_node.embedding = node_payload.get("embedding")
    return NodeWithScore(node=reconstructed_node, score=score)


async def call_retriever(private_input: ContextGetterInput, trace: dict):
    trace = ensure_trace(trace, "call_retriever")
    log_debug(trace, Debug(
        module="call_retriever",
        message=execution_time_info(
            function_name="call_retriever",
            description="Retrieve chunks from AI search service",
            status="START"
        )
    ))
    try:
        input_query = private_input.get("input_string")
        max_context_words = private_input.get("max_context_words")
        collection_name = private_input.get("collection_name")
        embedding_model = private_input.get("embedding_model")
        top_k = private_input.get("top_k")
        product_specialty_key = private_input.get("productSpecialtyKey")

        ai_search_instance: AiSearch = AiSearch(
            model_dir=str(Path(__file__).parent.parent.parent / 'models')
        )
        request_obj = QueryRequest(
            queries=[QueryItem(
                query=input_query,
                max_context_words=max_context_words,
                top_k=top_k,
                collection_name=collection_name,
                embedding_model=embedding_model
            )],
            productSpecialtyKey=product_specialty_key
        )
        results = await ai_search_instance.retrieve_chunks(request_obj, trace)
        # Flatten the 2d list - it will contain associated with only one query type
        query_nodes: List[dict] = []
        if results and isinstance(results, list):
            for result in results:
                query_nodes.extend(result.get("nodes", []))
        # Deserialize nodes as before
        context_nodes = [deserialize_node_custom(node) for node in query_nodes]
        log_debug(trace, Debug(
            module="call_retriever",
            message=execution_time_info(
                function_name="call_retriever",
                description="Successfully retrieved and deserialized chunks",
                status="END"
            )
        ))
        return {
            "context_nodes": context_nodes,
        }
    except Exception as e:
        log_error(trace, Error(
            module="query_enrichment_hyde_rag",
            code=1006,
            description=f"An error occurred in the retriever service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e
