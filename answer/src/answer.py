import os
import logging
from typing import Dict, Callable, List, Union
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException

import uvicorn
import requests
import logging 
import sys
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

from error_logger import (
    Error,
    Severity,
    log_error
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
    description="API for answering questions using Anthropic's Claude 3.7 Sonnet model",
    version="0.1.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Modify in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request format basemodel
class QuestionRequest(BaseModel):
    prompt_dict: Dict[str, str] = Field(..., description="Dictionary containing 'system' and 'user' prompts")

class AnswerResponse(BaseModel):
    answer: str


@app.post("/answer", response_model=AnswerResponse)
async def answer_question(request: QuestionRequest) -> Dict[str, str]:
    """
    Endpoint to call a model, given a prompt.    

    Args:
        request: QuestionRequest containing the prompt_dict with 'system' and 'user' prompts
        
    Returns:
        Dictionary containing the answer
    """
    try:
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
            model="claude-3-7-sonnet-latest",
            system=prompt_dict["system"], # Use system prompt from request
            messages=[
                {"role": "user", "content": prompt_dict["user"]} # Use user prompt from request
            ],
            max_tokens=MAX_TOKENS
        )
        
        answer = response.content[0].text
        log_error (
            Error(
                module="answer",
                code=101,
                description="Answer generated successfully.",
                excpetion=Exception("Answer generated successfully.")
            ),
            Severity.INFO
        )
        
        
        return {"answer": answer}
    
    except HTTPException as http_exc: # Re-raise HTTP exceptions
        raise http_exc
    except Exception as e:
        log_error(
            Error(
                module="answer",
                code=102,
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