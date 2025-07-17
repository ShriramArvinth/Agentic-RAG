from typing_extensions import Annotated, TypedDict
from langchain_core.messages import HumanMessage, SystemMessage
from typing import Dict, Optional, Union
import json
from typing import Iterator
from dotenv import load_dotenv
from .models import get_langchain_chat_model
from shared_kernel.error_logger import Info, Error, Severity, log_error
from shared_kernel.singleton_store import singleton_file_contents
from shared_kernel.fetch_configs import fetch_initial_config, fetch_data_files_from_gcs, initialize_configs
from .utils import log_start, log_end

# un-comment if testing this package separately
# load_dotenv()
# initialize_configs()

# TypedDict for QuestionRequest
class QuestionRequest(TypedDict, total=False):
    prompt_dict: Annotated[Dict[str, str], "Dictionary containing 'system' and 'user' prompts"]
    productSpecialtyKey: Annotated[str, "Product specialty key (e.g., 'bucket_name/directory_name')"]
    model_name: Annotated[Optional[str], "Optional model name to use (e.g., 'gemini-pro', 'claude-3-opus-20240229')"]
    json_schema: Annotated[Optional[Dict], "Optional JSON schema for structured output"]
    stream: Annotated[Optional[bool], "Whether to stream the response or not"]


# TypedDict for AnswerResponse
class AnswerResponse(TypedDict):
    answer: Annotated[Union[str, Dict], "The answer, as a string or dictionary"]

def fetch_service_specific_configs(service_specific_configs: dict, config_names: list[str], bucket_name: str, directory_name: str = "") -> list[str]:
    results = []
    file_paths_in_bucket = []
    dict_key = f"{bucket_name}/{directory_name}" if directory_name else bucket_name

    # first pass: separate inline vs file, preserve order
    for name in config_names:
        cfg = next((c for c in service_specific_configs if c["name"] == name), None)
        if cfg is None:
            raise ValueError(f"Config '{name}' not found in service_specific_configs")
        cfg_type = cfg.get("type")
        if cfg_type == "inline":
            results.append(cfg["value"])
        elif cfg_type == "file":
            # Check if file content is already cached in singleton_file_contents
            file_key = f"{dict_key}/{cfg['value']}"
            if file_key in singleton_file_contents:
                results.append(singleton_file_contents[file_key])
            else:
                file_paths_in_bucket.append(cfg["value"])
                results.append(None)
        else:
            raise ValueError(f"Unknown config type '{cfg_type}' for '{name}'")

    # fetch all file-type configs at once (only those not cached)
    if file_paths_in_bucket:
        fetched_files = fetch_data_files_from_gcs(
            bucket_name=bucket_name,
            directory_name=directory_name,
            file_paths_in_bucket=file_paths_in_bucket
        )
    else:
        fetched_files = []

    # second pass: fill in file results in original order and update cache
    file_idx = 0
    for i, val in enumerate(results):
        if val is None:
            file_name = file_paths_in_bucket[file_idx]
            file_key = f"{dict_key}/{file_name}"
            results[i] = fetched_files[file_idx]
            singleton_file_contents[file_key] = fetched_files[file_idx]
            file_idx += 1

    return results



def answer_question(request: QuestionRequest) -> Union[Dict[str, str], Iterator[Dict[str, str]]]:
    try:
        key_parts = request["productSpecialtyKey"].split('/', 1)
        if len(key_parts) < 2:
            err_msg = f"Invalid productSpecialtyKey format: '{request['productSpecialtyKey']}'. Expected 'bucket_name/directory_name'."
            log_error(Error(module="langchain_answer", code=201, description=err_msg, exception=ValueError(err_msg)), Severity.WARNING)
            raise ValueError(err_msg)
        bucket_name, directory_name = key_parts

        config_content_str = fetch_initial_config(bucket_name, directory_name)
        parsed_configs = config_content_str
        print(type(parsed_configs))
        answer_group = next(
            (group for group in parsed_configs.get("group", []) if group.get("name") == "answer"),
            None
        )

        if not answer_group:
            err_msg = f"'answer' group not found in configuration for {request['productSpecialtyKey']}"
            log_error(Error(module="langchain_answer", code=202, description=err_msg), Severity.ERROR)
            raise ValueError(err_msg)

        try:
            [config_model] = fetch_service_specific_configs(
                service_specific_configs=answer_group["configs"],
                bucket_name=bucket_name,
                directory_name=directory_name,
                config_names=["answer llm"]
            )
        except ValueError as ve:
            err_msg = f"Could not fetch 'answer llm' from config for {request['productSpecialtyKey']}: {ve}"
            log_error(Error(module="langchain_answer", code=203, description=err_msg, exception=ve), Severity.ERROR)
            raise ValueError(f"Configuration error: {ve}")
        except KeyError as ke:
            err_msg = f"'configs' key missing in answer_group for {request['productSpecialtyKey']}: {ke}"
            log_error(Error(module="langchain_answer", code=204, description=err_msg, exception=ke), Severity.ERROR)
            raise ValueError(f"Configuration error: {err_msg}")

        model_to_use: Optional[str] = None
        if request.get("model_name"):
            model_to_use = request["model_name"]
        else:
            model_to_use = config_model

        system_prompt_content = request["prompt_dict"].get("system", "")
        user_prompt_content = request["prompt_dict"].get("user")

        if not user_prompt_content:
            err_msg = "User prompt ('user') missing in prompt_dict or is empty."
            log_error(Error(module="langchain_answer", code=206, description=err_msg), Severity.WARNING)
            raise ValueError(err_msg)

        chat_model = get_langchain_chat_model(model_to_use)

        if request.get("json_schema"):
            chat_model = chat_model.with_structured_output(request["json_schema"])

        # setup langchain messages
        messages = []
        messages.append(SystemMessage(content=system_prompt_content))
        messages.append(HumanMessage(content=user_prompt_content))

        def _stream_response():
            log_start("langchain_answer","Streaming response started")
            response = chat_model.stream(messages)
            for chunk in response:
                if request.get("json_schema"):
                    answer = json.dumps(chunk)
                    log_end("langchain_answer", "Streaming first chunk")
                else:
                    answer = chunk.content
                    log_end("langchain_answer", "Streaming first chunk")
                yield AnswerResponse(answer=answer)

        if request.get("stream"):
            return _stream_response()
        else:
            log_start("langchain_answer","Generating Normal answer with Langchain")
            response = chat_model.invoke(messages)
            log_end("langchain_answer","Generating Normal answer with Langchain ended")
            if request.get("json_schema"):
                answer = json.dumps(response)
            else:
                answer = response.content
            return AnswerResponse(answer=answer)
    except Exception as e:
        err_msg = f"Error generating answer with Langchain: {str(e)}"
        log_error(Error(module="langchain_answer", code=200, description=err_msg, exception=e), Severity.CRITICAL)
        raise