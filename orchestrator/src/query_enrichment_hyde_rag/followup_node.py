import os
import time
import json
import requests
import requests.exceptions
from .shared_types import State, message_item
from .utils import fetch_service_specific_configs
from src.error_logger import log_error, Severity, Error


def followup_service(state: State):
    """
    Generate followup questions based on the user's original query and the generated answer.
    """
    max_retries = 3
    retry_delay = 2  

    try:
        # Check that the last message is from the answer service
        assert state["messages"][-1].type == "answer_response", (
            f"Followup service expects 'answer_response' message type, "
            f"but received {state['messages'][-1].type}."
        )

        # Get the answer from the answer response
        answer = state["messages"][-1].content["answer"]
        
        # Get user query from user input message
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        if not user_input_message:
            raise ValueError("User input query not found in state.")
        
        question = user_input_message.content["query"]
        productSpecialtyKey = user_input_message.content["productSpecialtyKey"]
        bucket, directory = productSpecialtyKey
        configs_json = user_input_message.content["config"]
        
        # Get orchestrator group configs
        orchestrator_group = next(
            (group for group in configs_json["group"] if group["name"] == "orchestrator"),
            None
        )
        
        if orchestrator_group is None:
            raise ValueError("Orchestrator group not found in configs")
        
        # Fetch the followup system prompt configuration from GCP
        [followup_system_prompt] = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
            bucket_name=bucket,
            directory_name=directory,
            config_names=["followup system prompt"]
        )
        
        # Construct the followup prompt using GCP config
        user_prompt = (
            f"Last question: {question}\n\n"
            f"Last answer: {answer}\n\n"
            f"Based on the above question and answer, generate 3 potential follow-up questions that a user might ask. "
            f"Output in JSON format with keys: \"questions\" (list)."
            f"Do not annotate your answer with ```json or any other formatting."
        )
        
        prompt_dict = {
            "system": followup_system_prompt,
            "user": user_prompt
        }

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
                        "model_name": "claude-3-5-haiku-20241022"
                    }, 
                    timeout=30  
                )
                response.raise_for_status()  
                data = response.json()       

                if "answer" not in data:
                    raise KeyError("Key 'answer' not found in the response from answer service API.")

                # Parse the JSON response to extract questions
                try:
                    followup_response = json.loads(data["answer"])
                    if "questions" not in followup_response:
                        raise KeyError("Key 'questions' not found in the followup response.")
                    
                    questions = followup_response["questions"]
                    if not isinstance(questions, list):
                        raise ValueError("Questions should be a list.")
                    
                    return {
                        "messages": [
                            message_item(
                                type="followup_response",
                                content={"questions": questions}
                            )
                        ]
                    }
                except (json.JSONDecodeError, KeyError, ValueError) as parse_error:
                    # If parsing fails, return empty questions list
                    log_error(Error(
                        module="query_enrichment_hyde_rag",
                        code=1011,
                        description=f"Failed to parse followup questions: {str(parse_error)}. Raw response: {data.get('answer', '')}",
                        exception=parse_error
                    ), Severity.WARN)
                    
                    return {
                        "messages": [
                            message_item(
                                type="followup_response",
                                content={"questions": []}
                            )
                        ]
                    }
                    
            except (requests.exceptions.RequestException, json.JSONDecodeError, KeyError) as e:
                last_exception = e
                retry_count += 1
                if retry_count < max_retries:
                    log_error(Error(
                        module="query_enrichment_hyde_rag",
                        code=1010,
                        description=f"Retry {retry_count}/{max_retries} for followup service after error: {str(e)}",
                        exception=e
                    ), Severity.WARN)
                    time.sleep(retry_delay)
                    retry_delay *= 2  
                else:
                    break 

        raise ValueError(f"Followup service failed after {max_retries} retries: {str(last_exception)}")

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1012,
            description=f"An error occurred in the followup service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e
