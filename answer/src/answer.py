import os
import logging
from typing import Dict
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
import json
import uvicorn
import logging 
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from error_logger import (
    Error,
    Info,
    Severity,
    log_error,
    log_info
)
from fetch_configs import fetch_initial_config, fetch_data_files_from_gcs
from model_providers import ModelFactory

load_dotenv()

startup_variables = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize the model factory
    try:
        startup_variables["model_factory"] = ModelFactory()
        log_info(Info(
            module="answer",
            message="Model factory initialized successfully"
        ))
    except Exception as e:
        log_error(
            Error(
                module="answer",
                code=100,
                description=f"Failed to initialize model factory: {str(e)}",
                exception=e
            ),
            Severity.ERROR
        )
        raise RuntimeError(f"Failed to initialize model factory: {str(e)}")

    yield

app = FastAPI(
    title="Answer API",
    description="API for answering questions",
    version="0.1.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request format basemodel
class QuestionRequest(BaseModel):
    prompt_dict: Dict[str, str] = Field(..., description="Dictionary containing 'system' and 'user' prompts")
    productSpecialtyKey: str
    model_name: str = Field(None, description="Optional model name to override config-based model selection")

class AnswerResponse(BaseModel):
    answer: str

def fetch_service_specific_configs(service_specific_configs: dict, config_names: list[str], bucket_name: str, directory_name: str = "") -> list[str]:
    results = []
    file_paths_in_bucket = []

    # first pass: separate inline vs file, preserve order
    for name in config_names:
        cfg = next((c for c in service_specific_configs if c["name"] == name), None)
        if cfg is None:
            raise ValueError(f"Config '{name}' not found in service_specific_configs")
        cfg_type = cfg.get("type")
        if cfg_type == "inline":
            results.append(cfg["value"])
        elif cfg_type == "file":
            file_paths_in_bucket.append(cfg["value"])
            results.append(None)
        else:
            raise ValueError(f"Unknown config type '{cfg_type}' for '{name}'")

    # fetch all file-type configs at once
    fetched_files = fetch_data_files_from_gcs(
        bucket_name=bucket_name,
        directory_name=directory_name,
        file_paths_in_bucket=file_paths_in_bucket
    )

    # second pass: fill in file results in original order
    file_idx = 0
    for i, val in enumerate(results):
        if val is None:
            results[i] = fetched_files[file_idx]
            file_idx += 1

    return results

@app.post("/answer", response_model=AnswerResponse)
async def answer_question(request: QuestionRequest) -> Dict[str, str]:
    try:
        key_parts = request.productSpecialtyKey.split('/', 1)
        if len(key_parts) < 2:
            raise ValueError(f"Invalid productSpecialtyKey format: '{request.productSpecialtyKey}'. Expected 'bucket_name/directory_name'.")
        bucket_name, directory_name = key_parts
        config_content_str = fetch_initial_config(bucket_name, directory_name)
        parsed_configs = json.loads(config_content_str)
        answer_group= next(
            (group for group in parsed_configs["group"] if group["name"] == "answer"),
            None
        )

        # Always fetch model from config first
        [config_model] = fetch_service_specific_configs(
            service_specific_configs=answer_group["configs"],
            bucket_name=bucket_name,
            directory_name=directory_name,
            config_names=["answer llm"]
        )

        # Use model_name from request if provided, otherwise use config model
        if request.model_name:
            model = request.model_name
            log_info(Info(
                module="answer", 
                message=f"Using model from request: {model} (config model: {config_model})"
            ))
        else:
            model = config_model
            log_info(Info(
                module="answer",
                message=f"Using model from config: {model}"
            ))

        prompt_dict = request.prompt_dict
        
        # Use the model factory to generate response
        model_factory = startup_variables["model_factory"]
        answer = model_factory.generate_response(
            model=model,
            system_prompt=prompt_dict["system"],
            user_prompt=prompt_dict["user"]
        )
        
        log_info(Info(
            module="answer",
            message=f"Answer generated successfully: {answer}"
        ))
        return {"answer": answer}
    
    except HTTPException as http_exc: # Re-raise HTTP exceptions
        raise http_exc
    except Exception as e:
        log_error(
            Error(
                module="answer",
                code=101,
                description=f"Error generating answer: {str(e)}",
                exception=e
            ),
            Severity.ERROR
        )
        raise HTTPException(
            status_code=500, 
            detail=f"Error generating answer: {str(e)}"
        )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("answer:app", host="0.0.0.0", port=port, reload=True)