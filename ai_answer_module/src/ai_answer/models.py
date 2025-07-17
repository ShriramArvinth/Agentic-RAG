import os
from dotenv import load_dotenv
from fastapi import HTTPException
from langchain_core.language_models.chat_models import BaseChatModel
from .error_logger import Error, Severity, log_error
from langchain.chat_models import init_chat_model
from .utils import log_start, log_end, log_exception


load_dotenv()

def infer_provider(model_name: str) -> str:
    """Infers the provider from the model name."""
    if not model_name:
        err_msg = "Model name is None or empty, cannot infer provider."
        log_error(Error(module="langchain_models", code=300, description=err_msg), Severity.ERROR)
        raise HTTPException(status_code=400, detail=err_msg)
        
    model_name_lower = model_name.lower()
    if "gemini" in model_name_lower:
        return "google_vertexai"
    elif "claude" in model_name_lower:
        return "anthropic"
    else:
        err_msg = f"Could not infer provider for model: {model_name}. Supported models contain 'gemini' or 'claude'."
        log_error(Error(module="langchain_models", code=301, description=err_msg), Severity.WARNING)
        raise HTTPException(
            status_code=400,
            detail=err_msg
        )

def get_langchain_chat_model(model_name: str) -> BaseChatModel:
    """Create a configurable chat model that can be dynamically configured with the specified model."""
    try:
        provider = infer_provider(model_name)
        
        log_start("answer_module_init_chat_model", f"Initializing configurable chat model with {model_name}")
        
        # Create a configurable model that can be changed at runtime
        configurable_model = init_chat_model(
            configurable_fields=("model", "model_provider", "temperature"),
            config_prefix="chat_model",
            temperature=0.0
        )
        
        if configurable_model is None:
            err_msg = f"Failed to create configurable chat model for {model_name}"
            log_error(Error(module="langchain_models", code=308, description=err_msg), Severity.ERROR)
            raise HTTPException(status_code=500, detail=err_msg)
        
        # Configure the model with the specified model and provider
        configured_model = configurable_model.with_config({
            "configurable": {
                "chat_model_model": model_name,
                "chat_model_model_provider": provider,
                "chat_model_temperature": 0.0
            }
        })
        
        log_end("answer_module_init_chat_model", f"Successfully initialized configurable chat model with {model_name}")
        
        return configured_model
        
    except HTTPException:
        # Re-raise HTTPExceptions from infer_provider
        raise
    except Exception as e:
        err_msg = f"Error initializing configurable chat model {model_name}: {str(e)}"
        log_error(Error(module="langchain_models", code=309, description=err_msg), Severity.ERROR)
        raise HTTPException(status_code=500, detail=err_msg)


