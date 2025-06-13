import os
import time
import json
import requests
import requests.exceptions
from .shared_types import State, message_item
from .utils import fetch_service_specific_configs
from src.error_logger import log_error, Severity, Error
from langchain.prompts import PromptTemplate


def answer_service(state: State):
    max_retries = 3
    retry_delay = 2  

    try:
        # Check that the last message is from the retriever service
        assert state["messages"][-1].type == "retriever_response", (
            f"Answer service expects 'retriever_response' message type, "
            f"but received {state['messages'][-1].type}."
        )

        # Get chunks from retriever response
        chunks = state["messages"][-1].content["chunks"]
        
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
        
        # Fetch the final step configurations from GCP
        final_step_system_prompt, final_step_template_with_context, final_step_template_without_context, condition_name = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
            bucket_name=bucket,
            directory_name=directory,
            config_names=["final step system prompt", "final step prompt template with context", "final step prompt template without context", "condition name"]
        )

        final_step_system_prompt = PromptTemplate.from_template(final_step_system_prompt)
        final_step_system_prompt = final_step_system_prompt.format(
            condition_name=condition_name
        )

        # Construct the prompt dictionary using GCP configs
        user_prompt = f"""
Please answer the following question:

{question}

"""
        
        # Add context if available
        if chunks and len(chunks) > 0:
            user_prompt += """
Here is some relevant context that may help you answer the question. 

"""
            # Add each context chunk with a separator
            for i, chunk in enumerate(chunks):
                user_prompt += f"""
---- Context Chunk {i+1} ----
{chunk}
"""
            
            user_prompt += """
---- End of Context ----

"""
            # Use the final step prompt template with context from GCP
            user_prompt += final_step_template_with_context
            user_prompt += """
These context chunks also contain
slugs at the beginning. While answering, make use of these slugs to embed them in markdown format. Always provide the slugs from the context if it has them:
"""
        else:
            # Use the final step prompt template without context from GCP
            user_prompt += final_step_template_without_context
        
        prompt_dict = {
            "system": final_step_system_prompt,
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
