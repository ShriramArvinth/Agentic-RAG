import os
import time
import json
import requests
import requests.exceptions
from .shared_types import State, message_item
from src.error_logger import log_error, Severity, Error


def answer_service(state: State):
    max_retries = 3
    retry_delay = 2  

    try:
        assert state["messages"][-1].type == "prompt_constructed", (
            f"Answer service expects 'prompt_constructed' message type, "
            f"but received {state['messages'][-1].type}."
        )

        if "prompt_dict" not in state["messages"][-1].content:
            raise KeyError(f"'prompt_dict' key not found in the content of 'prompt_constructed' message. Found keys: {list(state['messages'][-1].content.keys())}")

        prompt_dict = state["messages"][-1].content["prompt_dict"]
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        if not user_input_message:
            raise ValueError("User input query not found in state.")
        productSpecialtyKey = user_input_message.content["productSpecialtyKey"]
        answer_url = os.getenv("ANSWER_URL")
        if not answer_url:
            raise ValueError("ANSWER_URL environment variable is not set or empty.")

        retry_count = 0
        last_exception = None

        while retry_count < max_retries:
            try:
                response = requests.post(
                    url=answer_url,
                    headers={"Content-Type": "application/json"},
                    json={
                        "prompt_dict": prompt_dict,
                        "productSpecialtyKey": "/".join(productSpecialtyKey),
                    }, 
                    timeout=30  
                )
                response.raise_for_status()  
                data = response.json()       

                if "answer" not in data:
                    raise KeyError("Key 'answer' not found in the response from answer service API.")

                return {
                    "messages": [
                        message_item(
                            type="answer_response",
                            content={"answer": data["answer"]}
                        )
                    ]
                }
            except (requests.exceptions.RequestException, json.JSONDecodeError, KeyError) as e:
                last_exception = e
                retry_count += 1
                if retry_count < max_retries:
                    log_error(Error(
                        module="query_enrichment_hyde_rag",
                        code=1008,
                        description=f"Retry {retry_count}/{max_retries} for answer service after error: {str(e)}",
                        exception=e
                    ), Severity.WARN)
                    time.sleep(retry_delay)
                    retry_delay *= 2  
                else:
                    break 

        raise ValueError(f"Answer service failed after {max_retries} retries: {str(last_exception)}")

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1009,
            description=f"An error occurred in the answer service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e
