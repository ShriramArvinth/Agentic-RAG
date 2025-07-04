import os
import json
from .shared_types import State, message_item
from .utils import fetch_service_specific_configs
from src.error_logger import log_error, Severity, Error
from model_gateway.answer import QuestionRequest, AnswerResponse, answer_question


def followup_service(state: State):
    """
    Generate followup questions based on the user's original query and the generated answer.
    """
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

        try:
            req = QuestionRequest(
                prompt_dict=prompt_dict,
                productSpecialtyKey="/".join(productSpecialtyKey),
                model_name="claude-3-5-haiku-20241022"
            )
            resp: AnswerResponse = answer_question(req)
            if not hasattr(resp, 'answer'):
                raise ValueError("No answer returned from answer_question.")
            # Parse the JSON response to extract questions
            try:
                followup_response = json.loads(resp.answer)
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
                    description=f"Failed to parse followup questions: {str(parse_error)}. Raw response: {getattr(resp, 'answer', '')}",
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
        except Exception as e:
            log_error(Error(
                module="query_enrichment_hyde_rag",
                code=1010,
                description=f"Error in answer_question function: {str(e)}",
                exception=e
            ), Severity.ERROR)
            raise ValueError(f"Followup service failed: {str(e)}")

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1012,
            description=f"An error occurred in the followup service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e
