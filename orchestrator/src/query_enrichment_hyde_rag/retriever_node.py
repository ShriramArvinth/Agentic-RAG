import os
import time
import json
import requests
import requests.exceptions
from .shared_types import State, message_item, RetryFailureError
from src.error_logger import log_error, Severity, Error
from typing import Dict, Any, List
from llama_index.core.schema import BaseNode, ImageNode, IndexNode, TextNode, NodeWithScore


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


def retriever_service(state: State):
    max_retries = 3
    retry_delay = 2
    
    try: 
        # original user query
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        if not user_input_message:
            raise ValueError("User input query not found in state.")
        
        original_query = user_input_message.content["query"]
        productSpecialtyKey = user_input_message.content["productSpecialtyKey"]
        
        # enriched query and HYDE query from retriever_results
        enriched_query = None
        hyde_query = None
        
        for result in state.get("retriever_results", []):
            if result.type == "query_enrichment_response":
                enriched_query = result.content.get("enriched_query")
            elif result.type == "hyde_response":
                hyde_query = result.content.get("hyde_query")
        
        queries = [
            {"query": original_query, "type": "query"},
            {"query": enriched_query, "type": "query_enrichment"},
            {"query": hyde_query, "type": "hyde"}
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
                        "productSpecialtyKey": "/".join(productSpecialtyKey),
                    }, timeout=30
                )
                response.raise_for_status()
                data = response.json()
                
                # Flatten the 2d list - interleave nodes from all 3 types while flattening
                query_nodes: List[List[NodeWithScore]] = [result["nodes"] for result in data["results"]]
                interleaved_nodes: List[NodeWithScore] = []
                max_length = max(len(nodes) for nodes in query_nodes) if query_nodes else 0
                for i in range(max_length):
                    for nodes in query_nodes:
                        if i < len(nodes):
                            interleaved_nodes.append(nodes[i])
                

                # prepare the content of the chunk
                formatted_chunks: List[str] = []
                for serialized in interleaved_nodes:
                    node_with_score: NodeWithScore = deserialize_node_custom(serialized)
                    slug_list = node_with_score.node.metadata["section_slug"]
                    # prepend a # for every slug
                    slug_str = ", ".join(map(lambda s: f"# {s}", slug_list))
                    content = node_with_score.node.get_content()
                    chunk_text = f"{slug_str}\n\n{content}"
                    formatted_chunks.append(chunk_text)

                return {
                    "messages": [
                        message_item(
                            type="retriever_response",
                            content={
                                "chunks": formatted_chunks,
                            }
                        )
                    ]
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
