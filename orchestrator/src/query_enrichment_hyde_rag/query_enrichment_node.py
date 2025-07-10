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

def query_enrichment(state: State) -> State:
    from datetime import datetime
    now = datetime.now()
    print(f"[query_enrichment START] Minute: {now.minute}, Second: {now.second}")
    try:
        assert state["messages"][-1].type == "user_input", f"Expected user_input but got {state['messages'][-1].type}"
        query = state["messages"][-1].content["query"]
        bucket, directory = state["messages"][-1].content["productSpecialtyKey"]
        configs_json = state["messages"][-1].content["config"]
        orchestrator_group = next(
            (group for group in configs_json["group"] if group["name"] == "orchestrator"),
            None
        )

        # fetch query enrichment bias as well
        medical_kb_base_info, query_enrichment_model, query_enrichment_prompt_template_str, condition_name, qe_bias = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
            bucket_name=bucket,
            directory_name=directory,
            config_names=[
                "medical knowledge base details",
                "query enrichment model",
                "query enrichment prompt template",
                "condition name",
                "query enrichment bias"
            ]
        )
        
        query_enrichment_prompt_template = PromptTemplate.from_template(query_enrichment_prompt_template_str)
        query_enrichment_prompt = query_enrichment_prompt_template.format(
            medical_kb_base_info=medical_kb_base_info,
            query=query,
            condition_name=condition_name
        )

        request_data = {
            "prompt_dict": {
                "system": "You are a helpful assistant",
                "user": query_enrichment_prompt
            },
            "productSpecialtyKey": f"{bucket}/{directory}",
            "model_name": query_enrichment_model,
            "json_schema": {
                "title": "Enriched_Query_Schema",
                "description": "JSON schema for the enriched_query field in the response",
                "type": "object",
                "properties": {
                    "enriched_query": {"type": "string"}
                },
                "required": ["enriched_query"]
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
                enriched_query = json.loads(response_text, strict=False)["enriched_query"]
            except (KeyError, json.JSONDecodeError) as e:
                now = datetime.now()
                print(f"[query_enrichment END-EXCEPTION] Minute: {now.minute}, Second: {now.second}")
                raise ValueError(f"Failed to parse enriched query from response: {str(e)}")
            now = datetime.now()
            print(f"[query_enrichment END] Minute: {now.minute}, Second: {now.second}")
            return {
                "QEContextGetterInput": {
                    "input_string": enriched_query,
                    "prune_bias": qe_bias,
                    "productSpecialtyKey": f"{bucket}/{directory}"
                }
            }
        except Exception as e:
            log_error(Error(
                module="query_enrichment_hyde_rag",
                code=1002,
                description=f"Error in answer_question function: {str(e)}",
                exception=e
            ), Severity.ERROR)
            now = datetime.now()
            print(f"[query_enrichment END-EXCEPTION] Minute: {now.minute}, Second: {now.second}")
            raise ValueError(f"Query enrichment failed: {str(e)}")

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1002,
            description=f"An error occurred during query enrichment: {str(e)}",
            exception=e
        ), Severity.ERROR)
        now = datetime.now()
        print(f"[query_enrichment END-EXCEPTION] Minute: {now.minute}, Second: {now.second}")
        raise e

async def qe_retriever(state: State) -> State:
    from datetime import datetime
    now = datetime.now()
    print(f"[qe_retriever START] Minute: {now.minute}, Second: {now.second}")
    context_nodes = (await call_retriever(state["QEContextGetterInput"])).get("context_nodes")
    now = datetime.now()
    print(f"[qe_retriever END] Minute: {now.minute}, Second: {now.second}")
    return {
        "context_nodes": context_nodes
    }