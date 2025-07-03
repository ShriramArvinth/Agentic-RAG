import os
import json
from pathlib import Path
from dotenv import load_dotenv
from fastapi import HTTPException
from langchain_google_vertexai import ChatVertexAI
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel
from google.oauth2 import service_account
from error_logger import Error, Severity, log_error

load_dotenv()

def infer_provider(model_name: str) -> str:
    """Infers the provider from the model name."""
    if not model_name:
        err_msg = "Model name is None or empty, cannot infer provider."
        log_error(Error(module="langchain_models", code=300, description=err_msg), Severity.ERROR)
        raise HTTPException(status_code=400, detail=err_msg)
        
    model_name_lower = model_name.lower()
    if "gemini" in model_name_lower:
        return "vertexai"
    elif "claude" in model_name_lower:
        return "anthropic"
    else:
        err_msg = f"Could not infer provider for model: {model_name}. Supported models contain 'gemini' or 'claude'."
        log_error(Error(module="langchain_models", code=301, description=err_msg), Severity.WARNING)
        raise HTTPException(
            status_code=400,
            detail=err_msg
        )

def _get_vertex_ai_chat_model(model_name: str) -> BaseChatModel:

    # service_account_file_path = Path(__file__).resolve().parent.parent / "secrets" / "vertex_service_account.json"
    try:
        # with open(service_account_file_path, 'r') as f:
        #     service_account_info = json.load(f)
        # project_id = service_account_info.get("project_id")
        # credentials = service_account.Credentials.from_service_account_file(
        #     filename=str(service_account_file_path)
        # )
        chat_model = ChatVertexAI(
            model_name=model_name, 
            # project=project_id,
            # location="us-central1", 
            # credentials=credentials,
        )
        return chat_model
    except Exception as e: 
        # err_msg = f"Error setting up Vertex AI provider for model {model_name} (service account file: {service_account_file_path}): {e}"
        # log_error(Error(module="langchain_models", code=308, description=err_msg, exception=e), Severity.CRITICAL)
        raise HTTPException(status_code=500, detail=f"Error setting up Vertex AI provider: {e}")


def _get_anthropic_chat_model(model_name: str) -> BaseChatModel:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    
    chat_model = ChatAnthropic(
        model=model_name,
        anthropic_api_key=api_key,
    )
    return chat_model

def get_langchain_chat_model(model_name: str) -> BaseChatModel:
    provider = infer_provider(model_name) 
    
    if provider == "vertexai":
        return _get_vertex_ai_chat_model(model_name)
    elif provider == "anthropic":
        return _get_anthropic_chat_model(model_name)
    else:
        err_msg = f"Unsupported provider '{provider}' determined for model {model_name}. This indicates an issue in 'infer_provider'."
        log_error(Error(module="langchain_models", code=307, description=err_msg), Severity.ERROR)
        raise HTTPException(status_code=500, detail=err_msg)
