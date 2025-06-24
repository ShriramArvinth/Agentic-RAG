import os
import time
import json
import requests
import requests.exceptions
from typing_extensions import TypedDict
from .shared_types import RetryFailureError
from src.error_logger import log_error, Severity, Error
from typing import Dict, Any, List
from llama_index.core.schema import ImageNode, IndexNode, TextNode, NodeWithScore

class ContextGetterInput(TypedDict):
    input_string: str
    prune_bias: int
    productSpecialtyKey: str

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


def call_retriever(private_input: ContextGetterInput):
    max_retries = 3
    retry_delay = 2
    
    try: 
        input_query = private_input.get("input_string")
        bias = private_input.get("prune_bias")
        queries = [
            {
                "query": input_query,
                "bias": bias
            }
        ]
        
        retriever_url = os.getenv("RETRIEVER_URL")
        retry_count = 0
        last_exception = None
        
        while retry_count < max_retries:
            try:
                response = requests.post(
                    url=retriever_url,
                    headers={"Content-Type": "application/json"},
                    json={
                        "queries": queries,
                        "productSpecialtyKey": private_input.get("productSpecialtyKey"),
                    }, timeout=30
                )
                response.raise_for_status()
                data = response.json()
                

                # Flatten the 2d list - it will contain associated with only one query type
                query_nodes: List[List[dict]] = [result["nodes"] for result in data["results"]]
                query_nodes: List[dict] = [node for sublist in query_nodes for node in sublist]
                
                return {
                    "context_nodes": query_nodes,
                }

            except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
                last_exception = e
                retry_count += 1
                if retry_count < max_retries:
                    log_error(Error(
                        module="query_enrichment_hyde_rag",
                        code=1005,
                        description=f"Retry {retry_count}/{max_retries} for retriever service after error: {str(e)}",
                        exception=e
                    ), Severity.WARN)
                    time.sleep(retry_delay)
                    retry_delay *= 2
                else:
                    break
        
        # All retries failed
        raise RetryFailureError(f"Retriever service failed after {max_retries} retries: {str(last_exception)}")
    
    except Exception as e: 
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1006,
            description=f"An error occurred in the retriever service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e
