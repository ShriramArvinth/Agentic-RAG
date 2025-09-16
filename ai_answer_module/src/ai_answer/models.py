import os
from typing import Any
from fastapi import HTTPException
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_vertexai import ChatVertexAI
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI
from shared_kernel.error_logger import log_info, Info, log_debug, Debug, log_error, Error, Severity
from shared_kernel import ensure_trace
from shared_kernel.utils import execution_time_info
from dotenv import load_dotenv

load_dotenv()

def infer_provider(trace: dict, model_name: str) -> str:
    """Infers the provider from the model name."""
    trace = ensure_trace(trace, "infer_provider")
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
        err_msg = f"Could not infer provider for model: {model_name}. Supported models contain 'gemini', 'claude', or 'gpt'/'openai'."
        log_error(trace, Error(module="langchain_models", code=301, description=err_msg), Severity.WARNING)
        raise HTTPException(
            status_code=400,
            detail=err_msg
        )

def get_langchain_chat_model(trace: dict, model_name: str, model_configs: dict[str, Any]) -> BaseChatModel:
    """Create a configurable chat model that can be dynamically configured with the specified model."""
    trace = ensure_trace(trace, "get_langchain_chat_model")
    
    # Infer the actual provider to enable provider-specific parameters like top_k
    provider = infer_provider(trace, model_name)
    
    try:
        log_debug(trace, Debug(
            module="answer_module_init_chat_model",
            message=execution_time_info(
                function_name="get_langchain_chat_model",
                description=f"Initializing configurable chat model with {model_name} using provider {provider}",
                status="START"
            )
        ))
        # Handle None configs
        configs = model_configs if model_configs is not None else {}
        
        BASE_URL = os.getenv("LITELLM_BASE_URL")
        API_KEY = os.getenv("LITELLM_MASTER_KEY")

        if provider == "google_vertexai":
            # llm = ChatVertexAI(
            #     model_name=model_name,
            #     BASE_URL=BASE_URL,
            #     API_KEY=API_KEY,
            #     **configs
            # )
            llm = ChatOpenAI(
                openai_api_base=BASE_URL,
                api_key=API_KEY,
                model=model_name,
                **configs
            )
        elif provider == "anthropic":
            llm = ChatAnthropic(
                model=model_name,
                base_url=BASE_URL,
                api_key=API_KEY,
                **configs
            )
            # llm = ChatOpenAI(
            #     openai_api_base=BASE_URL,
            #     api_key=API_KEY,
            #     model="claude-4-sonnet",
            #     **configs
            # )

        else:
            err_msg = f"Provider '{provider}' inferred from model '{model_name}' is not supported by this deployment. Supported: google_vertexai, anthropic."
            log_error(trace, Error(module="langchain_models", code=310, description=err_msg), Severity.ERROR)
            raise HTTPException(status_code=400, detail=err_msg)

        log_debug(trace, Debug(
            module="answer_module_init_chat_model",
            message=execution_time_info(
                function_name="get_langchain_chat_model",
                description=f"Successfully initialized configurable chat model with {model_name} using provider {provider}",
                status="END"
            )
        ))
        return llm
    except Exception as e:
        provider_name = provider if 'provider' in locals() else infer_provider(trace, model_name) if model_name else 'unknown'
        err_msg = f"Error initializing chat model {model_name} with provider {provider_name}: {str(e)}"
        log_error(trace, Error(module="langchain_models", code=309, description=err_msg, exception=e), Severity.ERROR)
        raise HTTPException(status_code=500, detail=err_msg)


