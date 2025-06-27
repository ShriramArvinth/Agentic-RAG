import json
from pathlib import Path
from typing_extensions import TypedDict
from src.error_logger import log_error, Severity, Error
from typing import Dict, Any, List
from llama_index.core.schema import ImageNode, IndexNode, TextNode, NodeWithScore
from ai_search.retrieve import AiSearch, QueryRequest, QueryItem  # Import AiSearch, QueryRequest, QueryItem for clarity
from ai_search.retriever_logic import WeaviateRetriever


class ContextGetterInput(TypedDict):
    input_string: str
    prune_bias: int
    productSpecialtyKey: str
    ai_search_instance: AiSearch  # Specify AiSearch type for clarity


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


async def call_retriever(private_input: ContextGetterInput):
    """
    Async: Calls the retriever using the provided ai_search_instance instead of HTTP service.
    """
    try:
        input_query = private_input.get("input_string")
        bias = private_input.get("prune_bias")
        product_specialty_key = private_input.get("productSpecialtyKey")
        vector_store: WeaviateRetriever = private_input.get("vector_store")
        service_account_path = Path(__file__).parent.parent.parent / 'secrets' / 'buckets_service_account.json'
        with open(service_account_path) as f:
            service_account_info = json.load(f)

        ai_search_instance: AiSearch = AiSearch(
            service_account_info=service_account_info,
            model_dir=str(Path(__file__).parent.parent.parent / 'models'),
            weaviate_retriever=vector_store
        )
        request_obj = QueryRequest(
            queries=[QueryItem(query=input_query, bias=bias)],
            productSpecialtyKey=product_specialty_key
        )
        results = await ai_search_instance.retrieve_chunks(request_obj)
        # Flatten the 2d list - it will contain associated with only one query type
        query_nodes: List[dict] = []
        if results and isinstance(results, list):
            for result in results:
                query_nodes.extend(result.get("nodes", []))
        # Deserialize nodes as before
        context_nodes = [deserialize_node_custom(node) for node in query_nodes]
        return {
            "context_nodes": context_nodes,
        }
    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1006,
            description=f"An error occurred in the retriever service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e
