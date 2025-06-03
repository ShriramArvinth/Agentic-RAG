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
from anthropic import Anthropic
from dotenv import load_dotenv
from error_logger import (
    Error,
    Severity,
    log_error
)
from fetch_configs import fetch_initial_config, fetch_data_files_from_gcs

load_dotenv()



logger=logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s - %(message)s"
)
# Hardcoded constants
MAX_TOKENS = 1024

startup_variables = {}

@asynccontextmanager
async def lifespan(app: FastAPI):

    # Anthropic client initialization 
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        log_error(
            Error(
                module="answer",
                code=100,
                description="ANTHROPIC_API_KEY environment variable not set",
                excpetion=Exception("ANTHROPIC_API_KEY environment variable not set")
            ),
            Severity.ERROR
        )
        
        raise RuntimeError("ANTHROPIC_API_KEY environment variable not set")
    
    
    startup_variables["anthropic_client"] = Anthropic(api_key=api_key)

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

        [model] = fetch_service_specific_configs(
            service_specific_configs=answer_group["configs"],
            bucket_name=bucket_name,
            directory_name=directory_name,
            config_names=["answer llm"]
        )

        prompt_dict = request.prompt_dict
        if "system" not in prompt_dict or "user" not in prompt_dict:
            
            raise HTTPException(
                status_code=400,
                detail="Request body must contain a 'prompt_dict' with 'system' and 'user' keys."
            )

        if "anthropic_client" not in startup_variables:
             
             raise HTTPException(
                 status_code=500,
                 detail="Internal server error: Anthropic client not available."
             )

        response = startup_variables["anthropic_client"].messages.create(
            model=model,
            system=prompt_dict["system"], # Use system prompt from request
            messages=[
                {"role": "user", "content": prompt_dict["user"]} # Use user prompt from request
            ],
            max_tokens=MAX_TOKENS
        )
        
        answer = response.content[0].text
        
        
        logger.info(f"Answer generated successfully: {answer}")
        return {"answer": answer}
    
    except HTTPException as http_exc: # Re-raise HTTP exceptions
        raise http_exc
    except Exception as e:
        log_error(
            Error(
                module="answer",
                code=101,
                description=f"Error generating answer: {str(e)}",
                excpetion=e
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