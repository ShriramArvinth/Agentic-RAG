import os
import json
import requests
from dotenv import load_dotenv
from langchain.prompts import PromptTemplate
from .shared_types import State, message_item
from .utils import fetch_service_specific_configs
from src.error_logger import log_error, Severity, Error

# Load environment variables from .env file
load_dotenv()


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
        
        answer_url = os.getenv("ANSWER_URL")

        medical_kb_base_info, hyde_model, hyde_query_prompt_template, condition_name = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
            bucket_name=bucket,
            directory_name=directory,
            config_names=["medical knowledge base details", "hyde model", "hyde query prompt template", "condition name"] 
        )
        
        hyde_query_prompt_template = PromptTemplate.from_template(hyde_query_prompt_template)
        hyde_prompt = hyde_query_prompt_template.format(
            medical_kb_base_info=medical_kb_base_info,
            query=query,
            condition_name=condition_name
        )

        request_data = {
            "prompt_dict": {
                "system": "You are a helpful assistant",
                "user": hyde_prompt
            },
            "productSpecialtyKey": f"{bucket}/{directory}",
            "model_name": hyde_model,
            "json_schema": {
                "title": "Hyde_Query_Schema",
                "description": "JSON schema for the hyde_query field in the response",
                "type": "object",
                "properties": {
                    "hyde_query": {"type": "string"}
                },
                "required": ["hyde_query"]
            }
        }

        # Call answer service
        response = requests.post(answer_url, json=request_data)
        response.raise_for_status()
        
        answer_response = response.json()
        response_text = answer_response.get("answer", "")

        try:
            print(response_text)
            hyde_query = json.loads(response_text, strict=False)["hyde_query"]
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
            exception=e
        ), Severity.ERROR)
        raise e
