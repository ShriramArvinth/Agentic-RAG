import os
import json
from dotenv import load_dotenv
from langchain.prompts import PromptTemplate
from .shared_types import State
from .utils import fetch_service_specific_configs
from src.error_logger import log_error, Severity, Error
from .common_retriever import call_retriever
from model_gateway.answer import QuestionRequest, AnswerResponse, answer_question

# Load environment variables from .env file
load_dotenv()

def hypothetical_document_embeddings(state: State) -> State:
    from datetime import datetime
    now = datetime.now()
    print(f"[hypothetical_document_embeddings START] Minute: {now.minute}, Second: {now.second}")
    try:
        assert state["messages"][-1].type == "user_input", f"Expected user_input but got: {state['messages'][-1].type}"
        query = state["messages"][-1].content["query"]
        bucket, directory = state["messages"][-1].content["productSpecialtyKey"]
        configs_json = state["messages"][-1].content["config"]
        orchestrator_group = next(
            (group for group in configs_json["group"] if group["name"] == "orchestrator"),
            None
        )
        
        medical_kb_base_info, hyde_model, hyde_query_prompt_template, condition_name, hyde_bias = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
            bucket_name=bucket,
            directory_name=directory,
            config_names=[
                "medical knowledge base details",
                "hyde model",
                "hyde query prompt template",
                "condition name",
                "hyde bias"
            ] 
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

        # Call answer service using the Python function
        try:
            req = QuestionRequest(
                prompt_dict=request_data["prompt_dict"],
                productSpecialtyKey=request_data["productSpecialtyKey"],
                model_name=request_data["model_name"],
                json_schema=request_data["json_schema"]
            )
            resp = answer_question(req)
            # resp is a TypedDict, so access with ["answer"]
            response_text = resp["answer"]
            try:
                hyde_query = json.loads(response_text, strict=False)["hyde_query"]
            except (KeyError, json.JSONDecodeError) as e:
                print(e)
                if hasattr(e, 'doc') and hasattr(e, 'lineno') and hasattr(e, 'colno'):
                    print(e.doc.split('\n')[e.lineno - 1])
                    print("-" * (e.colno - 1) + "^")
                now = datetime.now()
                print(f"[hypothetical_document_embeddings END-EXCEPTION] Minute: {now.minute}, Second: {now.second}")
                raise ValueError(f"Failed to parse hyde query from response: {str(e)}")
            now = datetime.now()
            print(f"[hypothetical_document_embeddings END] Minute: {now.minute}, Second: {now.second}")
            return {
                "HYDEContextGetterInput": {
                    "input_string": hyde_query,
                    "prune_bias": hyde_bias,
                    "productSpecialtyKey": f"{bucket}/{directory}"
                }
            }
        except Exception as e:
            log_error(Error(
                module="query_enrichment_hyde_rag",
                code=1001,
                description=f"Error in answer_question function: {str(e)}",
                exception=e
            ), Severity.ERROR)
            now = datetime.now()
            print(f"[hypothetical_document_embeddings END-EXCEPTION] Minute: {now.minute}, Second: {now.second}")
            raise ValueError(f"Hyde service failed: {str(e)}")

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1001,
            description=f"An error occurred during hypothetical document embeddings: {str(e)}",
            exception=e
        ), Severity.ERROR)
        now = datetime.now()
        print(f"[hypothetical_document_embeddings END-EXCEPTION] Minute: {now.minute}, Second: {now.second}")
        raise e


async def hyde_retriever(state: State) -> State:
    from datetime import datetime
    now = datetime.now()
    print(f"[hyde_retriever START] Minute: {now.minute}, Second: {now.second}")
    context_nodes = (await call_retriever(state["HYDEContextGetterInput"])).get("context_nodes")
    now = datetime.now()
    print(f"[hyde_retriever END] Minute: {now.minute}, Second: {now.second}")
    return {
        "context_nodes": context_nodes
    }