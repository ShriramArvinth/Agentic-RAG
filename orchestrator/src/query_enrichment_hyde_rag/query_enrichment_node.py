
import os
import json
from dotenv import load_dotenv
from langchain.prompts import PromptTemplate
from .shared_types import State
from .utils import fetch_service_specific_configs, log_start, log_end, log_exception
from src.error_logger import log_error, Severity, Error
from .common_retriever import call_retriever
from model_gateway.answer import QuestionRequest, AnswerResponse, answer_question
from langgraph.config import get_stream_writer
from typing import Iterator

# Load environment variables from .env file
load_dotenv()


def query_enrichment(state: State) -> State:
    log_start("query_enrichment", "Enrich user query using LLM for better retrieval")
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
        # Fetch required configurations including the model name to use for query enrichment
        medical_kb_base_info, query_enrichment_model, query_enrichment_prompt_template_str, condition_name, qe_bias = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
            bucket_name=bucket,
            directory_name=directory,
            config_names=[
                "medical knowledge base details",
                "query enrichment model",  # This specifies which LLM model to use for query enrichment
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

        writer = get_stream_writer()
        req = QuestionRequest(
            prompt_dict=request_data["prompt_dict"],
            productSpecialtyKey=request_data["productSpecialtyKey"],
            model_name=request_data["model_name"],
            json_schema=request_data["json_schema"],
            stream=True
        )
        resp: Iterator[AnswerResponse] = answer_question(req)
        full_enriched_query = ""
        for chunk in resp:
            try:
                parsed_chunk = json.loads(chunk.get("answer"), strict=False)
                enriched_query_chunk = parsed_chunk.get("enriched_query", "")
                new_content = enriched_query_chunk.removeprefix(full_enriched_query)
            except (KeyError, json.JSONDecodeError) as e:
                print(e)
                if hasattr(e, 'doc') and hasattr(e, 'lineno') and hasattr(e, 'colno'):
                    print(e.doc.split('\n')[e.lineno - 1])
                    print("-" * (e.colno - 1) + "^")
                raise ValueError(f"Failed to parse enriched query from chunk: {str(e)}")
            writer({"qe_chunk": new_content})
            full_enriched_query += new_content
        writer({"qe_chunk_end": ""})

        log_end("query_enrichment", "Successfully enriched query using LLM")
        return {
            "QEContextGetterInput": {
                "input_string": full_enriched_query,
                "prune_bias": qe_bias,
                "productSpecialtyKey": f"{bucket}/{directory}"
            }
        }

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1002,
            description=f"An error occurred during query enrichment: {str(e)}",
            exception=e
        ), Severity.ERROR)
        log_exception("query_enrichment", "Error occurred during query enrichment")
        raise e

async def qe_retriever(state: State) -> State:
    log_start("qe_retriever", "Execute retrieval for enriched query")
    context_nodes = (await call_retriever(state["QEContextGetterInput"])).get("context_nodes")
    log_end("qe_retriever", "Successfully executed retrieval for enriched query")
    return {
        "context_nodes": context_nodes
    }