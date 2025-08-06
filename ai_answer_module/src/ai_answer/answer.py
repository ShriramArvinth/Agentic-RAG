from typing_extensions import Annotated, TypedDict
from langchain_core.messages import HumanMessage, SystemMessage
from typing import Dict, Optional, Union
import json
from typing import Iterator
from .models import get_langchain_chat_model
from shared_kernel.error_logger import Info, Error, Severity, Debug, log_error, log_info, log_debug, create_default_trace
from shared_kernel.utils import execution_time_info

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


class AnswerResponse(TypedDict):
    answer: Annotated[Union[str, Dict], "The answer, as a string or dictionary"]

def answer_question(request: QuestionRequest) -> Union[Dict[str, str], Iterator[Dict[str, str]]]:
    # Get or create trace for logging
    trace = request.get("trace") or create_default_trace("answer_question")
    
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
            log_error(trace, Error(module="langchain_answer", code=206, description=err_msg), Severity.WARNING)
            raise ValueError(err_msg)

        chat_model = get_langchain_chat_model(trace, model_to_use, request.get("model_configs"))

        if request.get("json_schema"):
            chat_model = chat_model.with_structured_output(request["json_schema"])

        # setup langchain messages
        messages = []
        messages.append(SystemMessage(content=system_prompt_content))
        messages.append(HumanMessage(content=user_prompt_content))

        def _stream_response():
            log_debug(trace, Debug(
                module="langchain_answer",
                message=execution_time_info(
                    function_name="_stream_response",
                    description="Streaming response started",
                    status="START"
                )
            ))
            response = chat_model.stream(messages)
            for chunk in response:
                if request.get("json_schema"):
                    answer = json.dumps(chunk)
                    log_debug(trace, Debug(
                        module="langchain_answer",
                        message=execution_time_info(
                            function_name="_stream_response",
                            description="Streaming first chunk",
                            status="END"
                        )
                    ))
                else:
                    answer = chunk.content
                    log_debug(trace, Debug(
                        module="langchain_answer",
                        message=execution_time_info(
                            function_name="_stream_response",
                            description="Streaming first chunk",
                            status="END"
                        )
                    ))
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
            response = chat_model.invoke(messages)
            log_debug(trace, Debug(
                module="langchain_answer",
                message=execution_time_info(
                    function_name="answer_question",
                    description="Generating Normal answer with Langchain ended",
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