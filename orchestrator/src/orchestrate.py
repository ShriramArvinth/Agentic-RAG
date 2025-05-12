import time
from typing import Annotated
import requests
from dataclasses import dataclass
from typing_extensions import TypedDict
from operator import add
from dotenv import load_dotenv 
import os
import requests.exceptions
import json
import logging
import sys
from dataclasses import asdict
from prompt_builder import construct_prompt_dict

load_dotenv()

from error_logger import (
    Error,
    Severity,
    log_error
)

@dataclass
class message_item:
    type: str
    content: dict[str, str]

    def to_dict(self):
        return asdict(self)

class State(TypedDict): 
    messages: Annotated[list[message_item], add]

def retriever_service(state: State):
    max_retries = 3
    retry_delay = 2
    
    try: 
        if state["messages"][-1].type == "user_input":
            query = state["messages"][-1].content["query"]
            retriever_url = os.getenv("RETRIEVER_URL")

            log_error(
                Error(
                    module="orchestrator",
                    code=100,
                    description=f"Connected to Retriever service at {retriever_url}",
                    excpetion=Exception("No exception")
                ),
                Severity.INFO
            )
            
            retry_count = 0
            last_exception = None
            
            while retry_count < max_retries:
                try:
                    response = requests.post(
                        url=retriever_url,
                        headers={"Content-Type": "application/json"},
                        json={
                            "query": query,
                            "embedding_model": "pubmedbert-base-embeddings",
                            "top_k": 5,
                            "collection_name": "Weight_loss_drugs_test"
                        },
                        timeout=30
                    )
                    response.raise_for_status()
                    data = response.json()
                    return {
                        "messages": [
                            message_item(
                                type="retriever_response",
                                content={
                                    "chunks": data["chunks"],
                                }
                            )
                        ]
                    }
                
                except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
                    last_exception = e
                    retry_count += 1
                    if retry_count < max_retries:
                        print(f"Retry {retry_count}/{max_retries} for retriever service after error: {str(e)}")
                        time.sleep(retry_delay)
                        retry_delay *= 2
                    else:
                        break
            log_error(
                Error(
                    module="orchestrator",
                    code=101,
                    description=f"Retriever service failed after {max_retries} retries: {str(last_exception)}",
                    excpetion=last_exception
                ),
                Severity.ERROR
            )
            # All retries failed
            raise ValueError(f"Retriever service failed after {max_retries} retries: {str(last_exception)}")
        
        else:
            error_message = f"Retriever service expects user_input, but received {state['messages'][-1].type}."
            log_error(
                Error(
                    module="orchestrator",
                    code=102
                    description=error_message,
                    excpetion=Exception(error_message)
                ),
                Severity.ERROR
            )
            raise ValueError(error_message)

    except Exception as e: 
        if isinstance(e, requests.exceptions.RequestException):
            error_type = "Request Error"
        elif isinstance(e, ValueError) and "Retriever service expects user_input" in str(e):
            error_type = "Input Type Error"
        else:
            error_type = "Processing Error"
        print(f"Retriever service {error_type}: {e}")
        return {
            "messages": [
                message_item(
                    type="retriever_error",
                    content={
                        "error": f"An error occurred during retriever processing: {str(e)}",
                    }
                )
            ]
        }

def prompt_constructor_service(state: State):
    try:
        last_node_output = state["messages"][-1]

        if last_node_output.type == "retriever_error":
            log_error(
                Error(
                    module="orchestrator",
                    code=103,
                    description=error_message,
                    excpetion=Exception(error_message)
                ),
                Severity.ERROR
            )
            raise ValueError(f"Failed due to retriever service error: {last_node_output.content.get('error')}")
            
        elif last_node_output.type == "retriever_response":
            chunks = last_node_output.content["chunks"]
            user_input_message = state["messages"][0] if state["messages"][0].type == "user_input" else None
            if not user_input_message:
                 
                 raise ValueError("User input query not found in state.") # Raise error if not found
                 
            
            question = user_input_message.content["query"]

            prompt_dict = construct_prompt_dict(question, chunks)

            return {
                "messages": [
                    message_item(
                        type="prompt_constructed",
                        content={
                            "prompt_dict": prompt_dict, # Store the dictionary
                        }
                    )
                ]
            }
        else:
            raise ValueError(f"Unexpected input from the previous node: {last_node_output.type}")

    except Exception as e:
        error_message = f"An error occurred during prompt construction: {str(e)}"
        log_error(
            Error(
                module="orchestrator",
                code=104,
                description=error_message,
                excpetion=e
            ),
            Severity.ERROR
        )
        print(error_message)
        return {
            "messages": [
                message_item(
                    type="prompt_construction_error",
                    content={
                        "error": error_message,
                    }
                )
            ]
        }

def answer_service(state: State):
    max_retries = 3
    retry_delay = 2
    
    try:
        last_node_output = state["messages"][-1]

        if last_node_output.type == "prompt_construction_error":
            log_error(
                Error(
                    module="orchestrator",
                    code=105,
                    description=error_message,
                    excpetion=Exception(error_message)
                ),
                Severity.ERROR
            )
            
            raise ValueError(f"Failed due to prompt construction error: {last_node_output.content.get('error')}")

        elif last_node_output.type == "prompt_constructed":
            prompt_dict = last_node_output.content["prompt_dict"]
            answer_url = os.getenv("ANSWER_URL")

            retry_count = 0
            last_exception = None
            
            while retry_count < max_retries:
                try:
                    response = requests.post(
                        url=answer_url,
                        headers={"Content-Type": "application/json"},
                        json={
                            "prompt_dict": prompt_dict, 
                        },
                        timeout=30
                    )
                    response.raise_for_status()
                    data = response.json()
                    return {
                        "messages": [
                            message_item(
                                type="answer_response",
                                content={
                                    "answer": data["answer"],
                                }
                            )
                        ]
                    }
                except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
                    last_exception = e
                    retry_count += 1
                    if retry_count < max_retries:
                        print(f"Retry {retry_count}/{max_retries} for answer service after error: {str(e)}")
                        time.sleep(retry_delay)
                        retry_delay *= 2
                    else:
                        break
            log_error(
                Error(
                    module="orchestrator",
                    code=106,
                    description=error_message,
                    excpetion=last_exception
                ),
                Severity.ERROR
            )
            
            raise ValueError(f"Answer service failed after {max_retries} retries: {str(last_exception)}")

        else:
            
            raise ValueError(f"Unexpected message type before answer service: {last_node_output.type}")

    except Exception as e:
        error_message = f"An error occurred during answer generation: {str(e)}"
        log_error(
            Error(
                module="orchestrator",
                code=107,
                description=error_message,
                excpetion=e
            ),
            Severity.ERROR
        )
        print(error_message) 
        return {
            "messages": [
                message_item(
                    type="answer_error",
                    content={
                        "error": error_message,
                    }
                )
            ]
        }
