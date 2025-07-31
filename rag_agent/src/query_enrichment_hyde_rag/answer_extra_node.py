import json
from concurrent.futures import ThreadPoolExecutor
from pydantic import BaseModel 
from .shared_types import State, message_item
from shared_kernel.fetch_configs import fetch_service_specific_configs
from shared_kernel.error_logger import log_error, Severity, Error, create_default_trace
from ai_answer.answer import QuestionRequest, answer_question
from langgraph.config import get_stream_writer


def answer_supplement(state: State):
    trace = state.get("trace", {"id": "unknown", "function": "answer_supplement"})
    # Find the user input message
    user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)

    # get the request configs and the configs from gcp
    request_configs = user_input_message.content.get("request_configs", {})
    bucket, directory = user_input_message.content["productSpecialtyKey"]

    followups_enabled, chattitle_enabled, additional_actions = fetch_service_specific_configs(
        trace=trace,
        module_name="orchestrator",
        bucket_name=bucket,
        directory_name=directory,
        config_names=["followup enabled", "chat title enabled", "additional actions"]
    )

    # resolve conflicts based on precedence
    followups_enabled = request_configs["followups"] or followups_enabled
    chattitle_enabled = request_configs["chatTitle"] or chattitle_enabled
    additional_actions = request_configs["additionalActions"] or additional_actions

    tasks = {}
    with ThreadPoolExecutor() as executor:
        if followups_enabled:
            tasks["followups"] = executor.submit(followup, state)
        if chattitle_enabled:
            tasks["chat_title"] = executor.submit(chat_title, state)
        if additional_actions:
            tasks["additional_actions"] = executor.submit(additionalActions, state, additional_actions)

        writer = get_stream_writer()
        merged = {}
        for name, future in tasks.items():
            result = future.result()
            merged.update(result)
            # Write only the relevant part to the stream as soon as it's ready
            writer({name: result.get(name)})

    return {
        "messages": [
            message_item(
                type="answer_supplement",
                content=merged
            )
        ]
    }

def followup(state: State):
    """
    Generate followup questions based on the user's original query and the generated answer.
    """
    trace = state.get("trace", {"id": "unknown", "function": "followup"})
    class followupmodel(BaseModel):
        questions: list[str]

    try:
        answer = state["messages"][-1].content["answer"]
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        question = user_input_message.content["query"]
        productSpecialtyKey = user_input_message.content["productSpecialtyKey"]
        bucket, directory = productSpecialtyKey

        [followup_system_prompt] = fetch_service_specific_configs(
            trace=trace,
            module_name="orchestrator",
            bucket_name=bucket,
            directory_name=directory,
            config_names=["followup system prompt"]
        )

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

        req = QuestionRequest(
            prompt_dict=prompt_dict,
            productSpecialtyKey="/".join(productSpecialtyKey),
            model_name="claude-3-5-haiku-20241022",
            trace=trace
        )
        resp = answer_question(req)
        followup_response = followupmodel(**json.loads(resp["answer"]))
        return {
            "followups": followup_response.questions
        }
    except Exception as e:
        log_error(trace, Error(
            module="query_enrichment_hyde_rag",
            code=1012,
            description=f"An error occurred in the followup service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        return {
            "followups": []
        }

def chat_title(state: State):
    trace = state.get("trace", {"id": "unknown", "function": "chat_title"})
    class chattitle(BaseModel):
        chat_title: str
    try:
        answer = state["messages"][-1].content["answer"]
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        question = user_input_message.content["query"]
        productSpecialtyKey = user_input_message.content["productSpecialtyKey"]

        chat_title_system_prompt = (
            "You are an assistant that generates concise, relevant, and human-friendly chat titles for conversations. "
            "Given a user's question and the answer provided, your task is to create a short, clear, and informative title that summarizes the main topic or intent of the conversation. "
            "Return only a JSON object with a single key 'chat_title' (string). Do not include any extra text, markdown, or formatting."
        )

        user_prompt = (
            f"User question: {question}\n\n"
            f"Answer: {answer}\n\n"
            f"Based on the above question and answer, generate a concise and relevant chat title summarizing the conversation. "
            f"Output in JSON format with key: chat_title (string). Do not annotate your answer with ```json or any other formatting."
        )

        prompt_dict = {
            "system": chat_title_system_prompt,
            "user": user_prompt
        }

        req = QuestionRequest(
            prompt_dict=prompt_dict,
            productSpecialtyKey="/".join(productSpecialtyKey),
            model_name="claude-3-5-haiku-20241022",
            trace=trace
        )
        resp = answer_question(req)
        chat_title_response = chattitle(**json.loads(resp["answer"]))
        return {
            "chat_title": chat_title_response.chat_title
        }
    except Exception as e:
        log_error(trace, Error(
            module="query_enrichment_hyde_rag",
            code=1022,
            description=f"An error occurred in the chat title service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        return {
            "chat_title": ""
        }

    
def additionalActions(state: State, additional_actions: list[dict]):
    trace = state.get("trace", {"id": "unknown", "function": "additionalActions"})
    answer = state["messages"][-1].content["answer"]
    user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
    question = user_input_message.content["query"]
    productSpecialtyKey = user_input_message.content["productSpecialtyKey"]

    from ai_answer.answer import QuestionRequest, answer_question
    import json
    from pydantic import BaseModel

    class ActionsResponse(BaseModel):
        actions: list[str]

    # Collect all enabled actions and their descriptions
    actions_list = []
    for action_item in additional_actions:
        action_name = action_item["name"]
        action_detailed_description = action_item["value"]
        actions_list.append({"name": action_name, "description": action_detailed_description})

    if not actions_list:
        return {"additional_actions": []}

    # Compose a single user prompt with all actions
    actions_str = "\n".join([
        f"- {a['name']}: {a['description']}" for a in actions_list
    ])
    user_prompt = (
        f"User question: {question}\n\n"
        f"Answer: {answer}\n\n"
        f"Available actions (with descriptions):\n{actions_str}\n\n"
        f"Based on the above, return a JSON object with a single key 'actions' (list of action names to suggest, empty if none). "
        f"Do not include any extra text, markdown, or formatting."
    )

    system_prompt = (
        "You are an assistant that generates additional actions based on a user's question and the provided answer. "
        "Given the user's question, the answer, and the list of available actions with their descriptions, determine which actions are relevant and should be suggested to the user. "
        "Return only a JSON object with a single key 'actions' (list of action names to suggest, empty if none). "
        "Do not include any extra text, markdown, or formatting."
    )

    json_schema = {
        "title": "additional actions schema",
        "description": "JSON schema for the actions field in the response",
        "type": "object",
        "properties": {
            "actions": {"type": "array", "items": {"type": "string"}}
        },
        "required": ["actions"]
    },

    prompt_dict = {
        "system": system_prompt,
        "user": user_prompt
    }

    req = QuestionRequest(
        prompt_dict=prompt_dict,
        productSpecialtyKey="/".join(productSpecialtyKey),
        model_name="claude-3-5-haiku-20241022",
        json_schema=json_schema,
        trace=trace
    )
    try:
        resp = answer_question(req)
        actions_response = ActionsResponse(**json.loads(resp["answer"]))
        return {"additional_actions": actions_response.actions}

    except Exception as e:
        from shared_kernel.error_logger import log_error, Severity, Error
        log_error(trace, Error(
            module="query_enrichment_hyde_rag",
            code=1042,
            description=f"An error occurred in the additionalActions service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        return {"additional_actions": []}

