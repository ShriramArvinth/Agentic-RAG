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
        assert state["messages"][-1].type == "hyde_and_query_enrichment_response", (
            f"Retriever service expects hyde_and_query_enrichment_response, but received {state['messages'][-1].type}."
        )

        # make sure that the query modification was successful
        if "combined_query" not in state["messages"][-1].content:
            log_error(Error(
                module="query_enrichment_hyde_rag",
                code=1004,
                description=f"Expected key 'combined_query', but found keys: {list(state['messages'][-1].content.keys())}",
                exception=KeyError("combined_query")
            ), Severity.ERROR)
            raise KeyError("combined_query")

        query = state["messages"][-1].content["combined_query"]
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        if not user_input_message:
            raise ValueError("User input query not found in state.")
        productSpecialtyKey = user_input_message.content["productSpecialtyKey"]
        retriever_url = os.getenv("RETRIEVER_URL")

        retry_count = 0
        last_exception = None
        
        while retry_count < max_retries:
            try:
                response = requests.post(
                    url=retriever_url,
                    headers={"Content-Type": "application/json"},
                    json={
                        "queries": [query],
                        "productSpecialtyKey": "/".join(productSpecialtyKey),
                    }, timeout=30
                )
                response.raise_for_status()
                data = response.json()
                return {
                    "messages": [
                        message_item(
                            type="retriever_response",
                            content={
                                "chunks": data["results"][0]["chunks"],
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
