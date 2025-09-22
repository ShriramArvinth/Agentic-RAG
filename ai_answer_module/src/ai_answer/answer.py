from typing_extensions import Annotated, TypedDict
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from typing import Dict, Optional, Union, AsyncGenerator
from langchain_core.runnables import RunnableLambda
import json
from .models import get_langchain_chat_model
from shared_kernel.error_logger import Info, Error, Severity, Debug, log_error, log_info, log_debug
from shared_kernel import ensure_trace
from shared_kernel.utils import execution_time_info
from shared_kernel.fetch_configs import initialize_configs

# un-comment if testing this package separately
# load_dotenv()
# initialize_configs()

class QuestionRequest(TypedDict, total=False):
    prompt_dict: Annotated[Dict[str, str], "Dictionary containing 'system' and 'user' prompts"]
    productSpecialtyKey: Annotated[str, "Product specialty key (e.g., 'bucket_name/directory_name')"]
    model_name: Annotated[str, "Model name to use (e.g., 'gemini-pro', 'claude-3-opus-20240229')"]
    model_configs: Annotated[Optional[Dict[str, Union[int, float]]], "Optional model configurations like temperature, max_tokens, etc."]
    json_schema: Annotated[Optional[Dict], "Optional JSON schema for structured output"]
    stream: Annotated[Optional[bool], "Whether to stream the response or not"]
    trace: Annotated[Optional[Dict], "Optional trace dictionary for logging"]
    conversation_history: Annotated[Optional[list], "List of prior Q/A dicts except the current (each: {question, answer})"]


class AnswerResponse(TypedDict):
    answer: Annotated[Union[str, Dict], "The answer, as a string or dictionary"]

async def answer_question(request: QuestionRequest) -> Union[AnswerResponse, AsyncGenerator[AnswerResponse, None]]:
    # Normalize provided trace; emit WARN if missing/malformed
    trace = ensure_trace(request.get("trace"), "answer_question")
    
    try:
        key_parts = request["productSpecialtyKey"].split('/', 1)
        if len(key_parts) < 2:
            err_msg = f"Invalid productSpecialtyKey format: '{request['productSpecialtyKey']}'. Expected 'bucket_name/directory_name'."
            log_error(trace, Error(module="langchain_answer", code=201, description=err_msg, exception=ValueError(err_msg)), Severity.WARNING)
            raise ValueError(err_msg)
        bucket_name, directory_name = key_parts

        model_to_use = request["model_name"]

        system_prompt_content = request["prompt_dict"].get("system", "")
        user_prompt_content = request["prompt_dict"].get("user")

        if not user_prompt_content:
            err_msg = "User prompt ('user') missing in prompt_dict or is empty."
            log_error(trace, Error(module="langchain_answer", code=206, description=err_msg, exception=ValueError(err_msg)), Severity.WARNING)
            raise ValueError(err_msg)

        chat_model = get_langchain_chat_model(trace, model_to_use, request.get("model_configs"))

        if request.get("json_schema"):
            chat_model = chat_model.with_structured_output(request["json_schema"])

        # setup langchain messages with optional conversation history
        messages = [SystemMessage(content=system_prompt_content)]

        history = request.get("conversation_history") or []
        # Each history item expected: {"question": str, "answer": str}
        for idx, item in enumerate(history):
            q = item.get("question") if isinstance(item, dict) else None
            a = item.get("answer") if isinstance(item, dict) else None
            if q:
                messages.append(HumanMessage(content=q))
            if a:
                messages.append(AIMessage(content=a))

        # Append the active user prompt last
        messages.append(HumanMessage(content=user_prompt_content))

        async def _stream_response() -> AsyncGenerator[AnswerResponse, None]:
            log_debug(trace, Debug(
                module="langchain_answer",
                message=execution_time_info(
                    function_name="_stream_response",
                    description="Streaming response started",
                    status="START"
                )
            ))
            response = chat_model.astream(messages)
            first_chunk = True
            async for chunk in response:
                if request.get("json_schema"):
                    answer = json.dumps(chunk)
                else:
                    answer = chunk.content
                if first_chunk:
                    log_debug(trace, Debug(
                        module="langchain_answer",
                        message=execution_time_info(
                            function_name="_stream_response",
                            description="Streaming first chunk",
                            status="END"
                        )
                    ))
                    first_chunk = False
                yield AnswerResponse(answer=answer)

        if request.get("stream"):
            return _stream_response()
        else:
            log_debug(trace, Debug(
                module="langchain_answer",
                message=execution_time_info(
                    function_name="answer_question",
                    description="Generating Normal answer with Langchain",
                    status="START"
                )
            ))
            response = await chat_model.ainvoke(messages)
            log_debug(trace, Debug(
                module="langchain_answer",
                message=execution_time_info(
                    function_name="answer_question",
                    description="Generated Normal answer with Langchain ended",
                    status="END"
                )
            ))
            if request.get("json_schema"):
                answer = json.dumps(response)
            else:
                answer = response.content
            return AnswerResponse(answer=answer)
    except Exception as e:
        err_msg = f"Error generating answer with Langchain: {str(e)}"
        log_error(trace, Error(module="langchain_answer", code=200, description=err_msg, exception=e), Severity.CRITICAL)
        raise

# Expose a Runnable-wrapped version for LangChain/Langfuse instrumentation.
# Downstream code (e.g., graph nodes) can invoke this to get a top-level run entry.
answer_question_runnable: RunnableLambda = RunnableLambda(answer_question)