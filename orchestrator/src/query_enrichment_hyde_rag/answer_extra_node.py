import json
from concurrent.futures import ThreadPoolExecutor
from pydantic import BaseModel 
from .shared_types import State, message_item
from shared_kernel.fetch_configs import fetch_service_specific_configs
from src.error_logger import log_error, Severity, Error
from model_gateway.answer import QuestionRequest, AnswerResponse, answer_question
from langgraph.config import get_stream_writer


def answer_supplement(state: State):
    # Find the user input message
    user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
    if not user_input_message:
        raise ValueError("User input query not found in state.")

    # get the request configs and the ones from gcp
    request_configs = user_input_message.content.get("request_configs", {})
    configs_json = user_input_message.content["config"]
    orchestrator_group = next(
        (group for group in configs_json.get("group", []) if group.get("name") == "orchestrator"),
        None
    )
    bucket, directory = user_input_message.content["productSpecialtyKey"]
    orchestrator_configs = orchestrator_group["configs"] if orchestrator_group else []
    followups_enabled, chattitle_enabled, additional_actions = fetch_service_specific_configs(
        service_specific_configs=orchestrator_configs,
        bucket_name=bucket,
        directory_name=directory,
        config_names=["followup enabled", "chat title enabled", "additional actions"]
    )
    askadoctor_enabled = next((item for item in additional_actions if item["name"] == "ask a doctor"), {}).get("value", False)

    # resolve conflicts based on precedence
    followups_enabled = request_configs.get("followups", followups_enabled)
    chattitle_enabled = request_configs.get("chatTitle", chattitle_enabled)
    askadoctor_enabled = request_configs.get("additionalActions").get("askadoctor", askadoctor_enabled)

    tasks = {}
    with ThreadPoolExecutor() as executor:
        if followups_enabled:
            tasks["followups"] = executor.submit(followup, state)
        if chattitle_enabled:
            tasks["chat_title"] = executor.submit(chat_title, state)
        if askadoctor_enabled:
            tasks["askadoctor"] = executor.submit(askaDoctor, state)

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
    class followupmodel(BaseModel):
        questions: list[str]

    try:
        answer = state["messages"][-1].content["answer"]
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        question = user_input_message.content["query"]
        productSpecialtyKey = user_input_message.content["productSpecialtyKey"]
        bucket, directory = productSpecialtyKey
        configs_json = user_input_message.content["config"]

        orchestrator_group = next(
            (group for group in configs_json["group"] if group["name"] == "orchestrator"),
            None
        )
        [followup_system_prompt] = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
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
            model_name="claude-3-5-haiku-20241022"
        )
        resp = answer_question(req)
        followup_response = followupmodel(**json.loads(resp["answer"]))
        return {
            "followups": followup_response.questions
        }
    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1012,
            description=f"An error occurred in the followup service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        return {
            "followups": []
        }

def chat_title(state: State):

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
            model_name="claude-3-5-haiku-20241022"
        )
        resp = answer_question(req)
        chat_title_response = chattitle(**json.loads(resp["answer"]))
        return {
            "chat_title": chat_title_response.chat_title
        }
    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1022,
            description=f"An error occurred in the chat title service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        return {
            "chat_title": ""
        }

def askaDoctor(state: State):
    class AskADoctorFlag(BaseModel):
        askadoctor: bool

    try:
        answer = state["messages"][-1].content["answer"]
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        question = user_input_message.content["query"]
        productSpecialtyKey = user_input_message.content["productSpecialtyKey"]

        askadoctor_system_prompt = (
            "You are a medical expert assistant. Given a user's medical question and the answer provided, decide if the user should be encouraged to consult a real doctor. "
            "Return only a JSON object with a single key 'askadoctor' (boolean). Set it to true if the question or answer suggests the need for professional medical advice, further evaluation, or if the answer is not sufficient for self-care. "
            "Set it to false if the answer is clear, safe, and does not require further medical attention. Do not include any extra text, markdown, or formatting."
        )

        user_prompt = (
            f"User medical question: {question}\n\n"
            f"Answer: {answer}\n\n"
            f"Based on the above, should the user be shown a call-to-action to consult a doctor? "
            f"Output in JSON format with key: askadoctor (boolean). Do not annotate your answer with ```json or any other formatting."
        )

        prompt_dict = {
            "system": askadoctor_system_prompt,
            "user": user_prompt
        }

        req = QuestionRequest(
            prompt_dict=prompt_dict,
            productSpecialtyKey="/".join(productSpecialtyKey),
            model_name="claude-3-5-haiku-20241022"
        )
        resp = answer_question(req)
        askadoctor_response = AskADoctorFlag(**json.loads(resp["answer"]))
        return {
            "askadoctor": askadoctor_response.askadoctor
        }
    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1032,
            description=f"An error occurred in the ask a doctor service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        return {
            "askadoctor": False
        }
