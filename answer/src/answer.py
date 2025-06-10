from langchain_core.messages import HumanMessage, SystemMessage
import os
from typing import Dict, Optional, Union # Added Union
from fastapi import FastAPI, HTTPException
import uvicorn
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
import json
from fetch_configs import fetch_initial_config, fetch_data_files_from_gcs
from models import get_langchain_chat_model
from error_logger import Info, log_info, Error, Severity, log_error

load_dotenv()

app = FastAPI(
    title="Answer API (Langchain)",
    description="API for answering questions"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class QuestionRequest(BaseModel):
    prompt_dict: Dict[str, str] = Field(..., description="Dictionary containing 'system' and 'user' prompts")
    productSpecialtyKey: str = Field(..., description="Product specialty key (e.g., 'bucket_name/directory_name')") # Added field
    model_name: Optional[str] = Field(None, description="Optional model name to use (e.g., 'gemini-pro', 'claude-3-opus-20240229')") # Changed to Optional
    json_schema: Optional[Dict] = Field(None, description="Optional JSON schema for structured output") # Added field

class AnswerResponse(BaseModel):
    answer: Union[str, Dict] # Changed type

def fetch_service_specific_configs(service_specific_configs: dict, config_names: list[str], bucket_name: str, directory_name: str = "") -> list[str]:
    results = []
    file_paths_in_bucket = []

    for name in config_names:
        cfg = next((c for c in service_specific_configs if c.get("name") == name), None)
        if cfg is None:
            raise ValueError(f"Config '{name}' not found in service_specific_configs")
        
        cfg_type = cfg.get("type")
        if cfg_type == "inline":
            results.append(cfg["value"])
        elif cfg_type == "file":
            file_paths_in_bucket.append(cfg["value"])
            results.append(None)
        else:
            raise ValueError(f"Unknown config type '{cfg_type}' for config '{name}'")

    if file_paths_in_bucket:
        fetched_files = fetch_data_files_from_gcs(
            bucket_name=bucket_name,
            directory_name=directory_name,
            file_paths_in_bucket=file_paths_in_bucket
        )
    else:
        fetched_files = []


    file_idx = 0
    for i, val in enumerate(results):
        if val is None:
            if file_idx < len(fetched_files):
                results[i] = fetched_files[file_idx]
                file_idx += 1
            else:
                raise RuntimeError("Mismatch in the number of fetched files and placeholders for file content.")
                
    return results

@app.post("/answer", response_model=AnswerResponse)
async def answer_question(request: QuestionRequest) -> Dict[str, str]:
    try:
        key_parts = request.productSpecialtyKey.split('/', 1)
        if len(key_parts) < 2:
            err_msg = f"Invalid productSpecialtyKey format: '{request.productSpecialtyKey}'. Expected 'bucket_name/directory_name'."
            log_error(Error(module="langchain_answer", code=201, description=err_msg, exception=ValueError(err_msg)), Severity.WARNING)
            raise ValueError(err_msg)
        bucket_name, directory_name = key_parts

        config_content_str = fetch_initial_config(bucket_name, directory_name)
        parsed_configs = json.loads(config_content_str)
        answer_group = next(
            (group for group in parsed_configs.get("group", []) if group.get("name") == "answer"),
            None
        )

        if not answer_group:
            err_msg = f"\\'answer\\' group not found in configuration for {request.productSpecialtyKey}"
            log_error(Error(module="langchain_answer", code=202, description=err_msg), Severity.ERROR)
            raise HTTPException(status_code=500, detail=err_msg)

        try:
            log_info(Info(module="langchain_answer", message=f"Fetching 'answer llm' config for {request.productSpecialtyKey}"))
            [config_model] = fetch_service_specific_configs(
                service_specific_configs=answer_group["configs"],
                bucket_name=bucket_name,
                directory_name=directory_name,
                config_names=["answer llm"]
            )
        except ValueError as ve:
            err_msg = f"Could not fetch 'answer llm' from config for {request.productSpecialtyKey}: {ve}"
            log_error(Error(module="langchain_answer", code=203, description=err_msg, exception=ve), Severity.ERROR)
            raise HTTPException(status_code=500, detail=f"Configuration error: {ve}")
        except KeyError as ke:
            err_msg = f"\\'configs\\' key missing in answer_group for {request.productSpecialtyKey}: {ke}"
            log_error(Error(module="langchain_answer", code=204, description=err_msg, exception=ke), Severity.ERROR)
            raise HTTPException(status_code=500, detail=f"Configuration error: {err_msg}")


        model_to_use: Optional[str] = None
        if request.model_name:
            model_to_use = request.model_name
        else:
            model_to_use = config_model

        system_prompt_content = request.prompt_dict.get("system", "")
        user_prompt_content = request.prompt_dict.get("user")

        if not user_prompt_content:
            err_msg = "User prompt (\\'user\\') missing in prompt_dict or is empty."
            log_error(Error(module="langchain_answer", code=206, description=err_msg), Severity.WARNING)
            raise HTTPException(status_code=400, detail=err_msg)

        chat_model = get_langchain_chat_model(model_to_use)
        
        if request.json_schema:
            chat_model = chat_model.with_structured_output(request.json_schema)
        
        # setup langchain messages
        messages = []
        messages.append(SystemMessage(content=system_prompt_content))
        messages.append(HumanMessage(content=user_prompt_content))
        
        response = chat_model.invoke(messages)
        if request.json_schema:
            answer = json.dumps(response)
        else:
            answer = response.content

        return {"answer": answer}

    except Exception as e:
        err_msg = f"Error generating answer with Langchain: {str(e)}"
        log_error(Error(module="langchain_answer", code=200, description=err_msg, exception=e), Severity.CRITICAL)
        raise HTTPException(
            status_code=500,
            detail=err_msg
        )

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8002))
    uvicorn.run(app, host="0.0.0.0", port=port)
