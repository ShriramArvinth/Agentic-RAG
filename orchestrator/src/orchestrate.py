from typing import Annotated
import requests
from dataclasses import dataclass
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END  
from operator import add
import asyncio
from dotenv import load_dotenv 
import os
import requests.exceptions
import json
from dataclasses import asdict

# Import prompt builder function
from prompt_builder import construct_prompt_dict

load_dotenv()

@dataclass
class message_item:
    type: str
    content: dict[str, str]

    def to_dict(self):
        return asdict(self)

class State(TypedDict): 
    messages: Annotated[list[message_item], add]

def retriever_service(state: State):
    try: 
        if state["messages"][-1].type == "user_input":
            query = state["messages"][-1].content["query"]
            retriever_url = os.getenv("RETRIEVER_URL")
            response = requests.post(
                url=retriever_url,
                headers={"Content-Type": "application/json"},
                json={"query": query}
            )
            response.raise_for_status() # Raises exceptions for bad status codes (4xx or 5xx)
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
        else:
            error_message = f"Retriever service expects user_input, but received {state['messages'][-1].type}."
            print(error_message)
            raise ValueError(error_message) # Raise exception instead of returning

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
        print(error_message) # Log the specific error
        return {
            "messages": [
                message_item(
                    type="prompt_construction_error",
                    content={
                        "error": error_message, # Consistent error message format
                    }
                )
            ]
        }

def answer_service(state: State):
    try:
        last_node_output = state["messages"][-1]

        if last_node_output.type == "prompt_construction_error":
            raise ValueError(f"Failed due to prompt construction error: {last_node_output.content.get('error')}")

        elif last_node_output.type == "prompt_constructed":
            prompt_dict = last_node_output.content["prompt_dict"] # Get the constructed prompt dict
            answer_url = os.getenv("ANSWER_URL")

            response = requests.post(
                url=answer_url,
                headers={"Content-Type": "application/json"},
                json={
                    "prompt_dict": prompt_dict, 
                }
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
        else:
            raise ValueError(f"Unexpected message type before answer service: {last_node_output.type}")

    except Exception as e:
        error_message = f"An error occurred during answer generation: {str(e)}"
        print(error_message) 
        return {
            "messages": [
                message_item(
                    type="answer_error",
                    content={
                        "error": error_message, # Consistent error message format
                    }
                )
            ]
        }