import os
import time
import json
import requests
import requests.exceptions
from .shared_types import State, message_item, RetryFailureError
from src.error_logger import log_error, Severity, Error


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
                
                # interleave chunks from all 3 types
                query_chunks = [result["chunks"] for result in data["results"]]
                interleaved_chunks = []
                max_length = max(len(chunks) for chunks in query_chunks) if query_chunks else 0
                for i in range(max_length):
                    for chunks in query_chunks:
                        if i < len(chunks):
                            interleaved_chunks.append(chunks[i])
                
                # Remove duplicates while preserving order
                unique_chunks = []
                seen = set()
                for chunk in interleaved_chunks:
                    if chunk not in seen:
                        seen.add(chunk)
                        unique_chunks.append(chunk)
                
                return {
                    "messages": [
                        message_item(
                            type="retriever_response",
                            content={
                                "chunks": unique_chunks,
                                "query_results": data["results"],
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
