import os
from typing import Any
from fastapi import HTTPException
from langchain_core.language_models.chat_models import BaseChatModel
from langchain.chat_models import init_chat_model
from shared_kernel.error_logger import log_info, Info, log_debug, Debug, log_error, Error, Severity, create_default_trace
from shared_kernel.utils import execution_time_info
from dotenv import load_dotenv

load_dotenv()

def infer_provider(trace: dict, model_name: str) -> str:
    """Infers the provider from the model name."""
    if trace is None:
        trace = create_default_trace()
    if not model_name:
        err_msg = "Model name is None or empty, cannot infer provider."
        log_error(trace, Error(module="langchain_models", code=300, description=err_msg), Severity.ERROR)
        raise HTTPException(status_code=400, detail=err_msg)
    model_name_lower = model_name.lower()
    if "gemini" in model_name_lower:
        return "google_vertexai"
    elif "claude" in model_name_lower:
        return "anthropic"
    else:
        err_msg = f"Could not infer provider for model: {model_name}. Supported models contain 'gemini' or 'claude'."
        log_error(trace, Error(module="langchain_models", code=301, description=err_msg), Severity.WARNING)
        raise HTTPException(
            status_code=400,
            detail=err_msg
        )

def get_langchain_chat_model(trace: dict, model_name: str, model_configs: dict[str, Any]) -> BaseChatModel:
    """Create a configurable chat model that can be dynamically configured with the specified model."""
    if trace is None:
        trace = create_default_trace()
    try:
        log_debug(trace, Debug(
            module="answer_module_init_chat_model",
            message=execution_time_info(
                function_name="get_langchain_chat_model",
                description=f"Initializing configurable chat model with {model_name} via LiteLLM proxy",
                status="START"
            )
        ))
        # Handle None configs
        configs = model_configs if model_configs is not None else {}
        
        BASE_URL = os.getenv("LITELLM_BASE_URL")
        API_KEY = os.getenv("LITELLM_MASTER_KEY")
        # Use OpenAI provider with LiteLLM proxy base_url (LiteLLM exposes OpenAI-compatible API)
        # Note: We always use "openai" provider because LiteLLM proxy expects OpenAI format
        # The actual model routing (Gemini/Claude/etc.) is handled by LiteLLM proxy based on model_name
        llm = init_chat_model(
            model = model_name,
            model_provider = "openai",
            base_url=BASE_URL,
            api_key=API_KEY,
            **configs
        )
        
        log_debug(trace, Debug(
            module="answer_module_init_chat_model",
            message=execution_time_info(
                function_name="get_langchain_chat_model",
                description=f"Successfully initialized configurable chat model with {model_name} via LiteLLM proxy",
                status="END"
            )
        ))
        return llm
    except Exception as e:
        err_msg = f"Error initializing configurable chat model {model_name} via LiteLLM proxy: {str(e)}"
        log_error(trace, Error(module="langchain_models", code=309, description=err_msg, exception=e), Severity.ERROR)
        raise HTTPException(status_code=500, detail=err_msg)


