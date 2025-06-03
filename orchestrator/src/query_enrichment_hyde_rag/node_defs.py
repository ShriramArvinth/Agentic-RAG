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
from anthropic import Anthropic
from textwrap import dedent
from dataclasses import asdict
from src.prompt_builder import construct_prompt_dict
from src.error_logger import log_error, Severity, Error
from src.fetch_configs import fetch_data_files_from_gcs
from langchain.prompts import PromptTemplate

load_dotenv()

# custom exception class
class RetryFailureError(Exception):
    """Custom exception for retry failures."""

@dataclass
class message_item:
    type: str
    content: dict[str, str]

    def to_dict(self):
        return asdict(self)

class State(TypedDict): 
    messages: Annotated[list[message_item], add]
    retriever_results: Annotated[list[message_item], add]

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

def hypothetical_document_embeddings(state: State):
    try:
        assert state["messages"][-1].type == "user_input", f"Expected user_input but got: {state['messages'][-1].type}"
        query = state["messages"][-1].content["query"]
        bucket, directory = state["messages"][-1].content["productSpecialtyKey"]
        configs_json = state["messages"][-1].content["config"]
        orchestrator_group = next(
            (group for group in configs_json["group"] if group["name"] == "orchestrator"),
            None
        )
        client = Anthropic(
            api_key=os.getenv("ANTHROPIC_API_KEY"),
        )

        medical_kb_base_info, hyde_model, hyde_query_prompt_template = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
            bucket_name=bucket,
            directory_name=directory,
            config_names=["medical knowledge base details", "hyde model", "hyde query prompt template"] 
        )
        
        hyde_query_prompt_template = PromptTemplate.from_template(hyde_query_prompt_template)
        hyde_prompt = hyde_query_prompt_template.format(
            medical_kb_base_info=medical_kb_base_info,
            query=query
        )

        response = client.messages.create(
            model=hyde_model,
            max_tokens=1024,
            system=[
                {
                    "type": "text",
                    "text": "You are a helpful assistant" + "\n",
                },
            ],
            messages=[{
                "role": "user",
                "content": hyde_prompt,
            }],
            stream=False
        )

        try:
            hyde_query = json.loads(response.content[0].text, strict=False)["hyde_query"]
        except (KeyError, json.JSONDecodeError) as e:
            print(e)
            print(e.doc.split('\n')[e.lineno - 1])
            print("-" * (e.colno - 1) + "^")
            raise ValueError(f"Failed to parse hyde query from response: {str(e)}")

        return {
            "retriever_results": [
                message_item(
                    type="hyde_response",
                    content={
                        "hyde_query": hyde_query,
                    }
                )
            ]
        }

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1001,
            description=f"An error occurred during hypothetical document embeddings: {str(e)}",
            excpetion=e
        ), Severity.ERROR)
        raise e

def query_enrichment(state: State):
    try:
        assert state["messages"][-1].type == "user_input", f"Expected user_input but got {state['messages'][-1].type}"
        query = state["messages"][-1].content["query"]
        bucket, directory = state["messages"][-1].content["productSpecialtyKey"]
        configs_json = state["messages"][-1].content["config"]
        orchestrator_group = next(
            (group for group in configs_json["group"] if group["name"] == "orchestrator"),
            None
        )

        client = Anthropic(
            api_key=os.getenv("ANTHROPIC_API_KEY"),
        )

        medical_kb_base_info, query_enrichment_model, query_enrichment_prompt_template_str = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
            bucket_name=bucket,
            directory_name=directory,
            config_names=["medical knowledge base details", "query enrichment model", "query enrichment prompt template"]
        )
        
        query_enrichment_prompt_template = PromptTemplate.from_template(query_enrichment_prompt_template_str)
        query_enrichment_prompt = query_enrichment_prompt_template.format(
            medical_kb_base_info=medical_kb_base_info,
            query=query
        )

        response = client.messages.create(
            model=query_enrichment_model,
            max_tokens=1024,
            system=[
                {
                    "type": "text",
                    "text": "You are a helpful assistant" + "\n",
                },
            ],
            messages=[{
                "role": "user",
                "content": query_enrichment_prompt, 
            }],
            stream = False
        )
        
        try:
            enriched_query = json.loads(response.content[0].text, strict=False)["enriched_query"]
        except (KeyError, json.JSONDecodeError) as e:
            raise ValueError(f"Failed to parse enriched query from response: {str(e)}")

        return {
            "retriever_results": [
                message_item(
                    type="query_enrichment_response",
                    content={
                        "enriched_query": enriched_query,
                    }
                )
            ]
        }

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1002,
            description=f"An error occurred during query enrichment: {str(e)}",
            excpetion=e
        ), Severity.ERROR)
        raise e

def combine_hyde_and_enriched_query(state: State):
    try:
        hyde_query = None
        enriched_query = None
        
        # Extract both modifications from retriever_results
        for result in state.get("retriever_results", []):
            if result.type == "hyde_response":
                hyde_query = result.content.get("hyde_query")
            elif result.type == "query_enrichment_response":
                enriched_query = result.content.get("enriched_query")
        
        # Check if have both query types are missing (because the previous super step can continue without an 
        # error even if one modification is successful)
        if not hyde_query and not enriched_query:
            raise ValueError(f"Neither HYDE nor enriched query found in state. Retriever results found: {state.get('retriever_results', [])}")
        
        # If one is missing, use the other one
        if not hyde_query:
            combined_query = enriched_query
            source = "enriched_query_only"
        elif not enriched_query:
            combined_query = hyde_query
            source = "hyde_query_only"
        else:
            combined_query = f"{hyde_query} \n\n {enriched_query}"
            source = "combined"
        
        return {
            "messages": [
                message_item(
                    type="hyde_and_query_enrichment_response",
                    content={
                        "combined_query": combined_query,
                        "source": source,
                        "hyde_query": hyde_query,
                        "enriched_query": enriched_query
                    }
                )
            ]
        }
    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1003,
            description=f"An error occurred during combining HYDE and enriched queries: {str(e)}",
            excpetion=e
        ), Severity.ERROR)
        raise e

def retriever_service(state: State):
    max_retries = 3
    retry_delay = 2
    
    try: 
        assert state["messages"][-1].type == "hyde_and_query_enrichment_response", (
            f"Retriever service expects hyde_and_query_enrichment_response, but received {state['messages'][-1].type}."
        )

        # make sure that the query modification was successful
        if "combined_query" not in state["messages"][-1].content:
            log_error(Error(
                module="query_enrichment_hyde_rag",
                code=1004,
                description=f"Expected key 'combined_query', but found keys: {list(state['messages'][-1].content.keys())}",
                excpetion=KeyError("combined_query")
            ), Severity.ERROR)
            raise KeyError("combined_query")

        query = state["messages"][-1].content["combined_query"]
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        if not user_input_message:
            raise ValueError("User input query not found in state.")
        productSpecialtyKey = user_input_message.content["productSpecialtyKey"]
        retriever_url = os.getenv("RETRIEVER_URL")

        retry_count = 0
        last_exception = None
        
        while retry_count < max_retries:
            try:
                response = requests.post(
                    url=retriever_url,
                    headers={"Content-Type": "application/json"},
                    json={
                        "queries": [query],
                        "productSpecialtyKey": "/".join(productSpecialtyKey),
                    }, timeout=30
                )
                response.raise_for_status()
                data = response.json()
                return {
                    "messages": [
                        message_item(
                            type="retriever_response",
                            content={
                                "chunks": data["results"][0]["chunks"],
                            }
                        )
                    ]
                }
            except (requests.exceptions.RequestException, json.JSONDecodeError) as e:
                last_exception = e
                retry_count += 1
                if retry_count < max_retries:
                    log_error(Error(
                        module="query_enrichment_hyde_rag",
                        code=1005,
                        description=f"Retry {retry_count}/{max_retries} for retriever service after error: {str(e)}",
                        excpetion=e
                    ), Severity.WARN)
                    time.sleep(retry_delay)
                    retry_delay *= 2
                else:
                    break
        
        # All retries failed
        raise RetryFailureError(f"Retriever service failed after {max_retries} retries: {str(last_exception)}")
    
    except Exception as e: 
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1006,
            description=f"An error occurred in the retriever service: {str(e)}",
            excpetion=e
        ), Severity.ERROR)
        raise e

def prompt_constructor_service(state: State):
    try:
        assert state["messages"][-1].type == "retriever_response", (
            f"Expected type is retriever_response, but received {state['messages'][-1].type}."
        )

        chunks = state["messages"][-1].content["chunks"]
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        if not user_input_message:
            raise ValueError("User input query not found in state.")
        question = user_input_message.content["query"]

        prompt_dict = construct_prompt_dict(question, chunks)

        return {
            "messages": [
                message_item(
                    type="prompt_constructed",
                    content={
                        "prompt_dict": prompt_dict, 
                    }
                )
            ]
        }

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1007,
            description=f"An error occurred during prompt construction: {str(e)}",
            excpetion=e
        ), Severity.ERROR)
        raise e

def answer_service(state: State):
    max_retries = 3
    retry_delay = 2  

    try:
        assert state["messages"][-1].type == "prompt_constructed", (
            f"Answer service expects 'prompt_constructed' message type, "
            f"but received {state['messages'][-1].type}."
        )

        if "prompt_dict" not in state["messages"][-1].content:
            raise KeyError(f"'prompt_dict' key not found in the content of 'prompt_constructed' message. Found keys: {list(state['messages'][-1].content.keys())}")

        prompt_dict = state["messages"][-1].content["prompt_dict"]
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        if not user_input_message:
            raise ValueError("User input query not found in state.")
        productSpecialtyKey = user_input_message.content["productSpecialtyKey"]
        answer_url = os.getenv("ANSWER_URL")
        if not answer_url:
            raise ValueError("ANSWER_URL environment variable is not set or empty.")

        retry_count = 0
        last_exception = None

        while retry_count < max_retries:
            try:
                response = requests.post(
                    url=answer_url,
                    headers={"Content-Type": "application/json"},
                    json={
                        "prompt_dict": prompt_dict,
                        "productSpecialtyKey": "/".join(productSpecialtyKey),
                    }, 
                    timeout=30  
                )
                response.raise_for_status()  
                data = response.json()       

                if "answer" not in data:
                    raise KeyError("Key 'answer' not found in the response from answer service API.")

                return {
                    "messages": [
                        message_item(
                            type="answer_response",
                            content={"answer": data["answer"]}
                        )
                    ]
                }
            except (requests.exceptions.RequestException, json.JSONDecodeError, KeyError) as e:
                last_exception = e
                retry_count += 1
                if retry_count < max_retries:
                    log_error(Error(
                        module="query_enrichment_hyde_rag",
                        code=1008,
                        description=f"Retry {retry_count}/{max_retries} for answer service after error: {str(e)}",
                        excpetion=e
                    ), Severity.WARN)
                    time.sleep(retry_delay)
                    retry_delay *= 2  
                else:
                    break 

        raise ValueError(f"Answer service failed after {max_retries} retries: {str(last_exception)}")

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1009,
            description=f"An error occurred in the answer service: {str(e)}",
            excpetion=e
        ), Severity.ERROR)
        raise e