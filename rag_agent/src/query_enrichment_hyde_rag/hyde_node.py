import json
from langchain.prompts import PromptTemplate
from .shared_types import State
from shared_kernel.fetch_configs import fetch_service_specific_configs
from shared_kernel.error_logger import log_error, Severity, Error, log_info, Info, log_debug, Debug
from .common_retriever import call_retriever
from ai_answer.answer import QuestionRequest, AnswerResponse, answer_question
from typing import Iterator
from langgraph.config import get_stream_writer
from shared_kernel.utils import execution_time_info


async def hypothetical_document_embeddings(state: State) -> State:
    # trace = state.get("trace", {"id": "unknown", "function": "hypothetical_document_embeddings"})
    trace = {"id": "unknown", "function": "hypothetical_document_embeddings"}

    log_debug(trace, Debug(
        module="hypothetical_document_embeddings",
        message=execution_time_info(
            function_name="hypothetical_document_embeddings",
            description="Generate hypothetical document using HYDE technique",
            status="START"
        )
    ))
    try:
        assert state["messages"][-1].type == "user_input", f"Expected user_input but got: {state['messages'][-1].type}"
        query = state["messages"][-1].content["query"]
        bucket, directory = state["messages"][-1].content["productSpecialtyKey"]
        
        medical_kb_base_info, hyde_model, hyde_query_prompt_template, condition_name = fetch_service_specific_configs(
            trace=trace,
            module_name="orchestrator",
            bucket_name=bucket,
            directory_name=directory,
            config_names=[
                "medical knowledge base details",
                "hyde model",
                "hyde query prompt template",
                "condition name"
            ] 
        )

        required_hyde_params = {
            "model name": None,
            "model params": None,
        }

        for item in hyde_model:
            name = item["name"]
            if name in required_hyde_params:
                if name == "model params":
                    required_hyde_params[name] = json.loads(item["value"])
                else:
                    required_hyde_params[name] = item["value"]

        missing = [name for name, value in required_hyde_params.items() if value is None]
        if missing:
            raise ValueError(f"Required parameter(s) {', '.join(missing)} not found in hyde model params")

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
            "model_name": required_hyde_params["model name"],
            "model_configs": required_hyde_params["model params"],
            "json_schema": {
                "title": "Hyde_Query_Schema",
                "description": "JSON schema for the hyde_query field in the response",
                "type": "object",
                "properties": {
                    "hyde_query": {"type": "string"}
                },
                "required": ["hyde_query"]
            },
            "stream": True,
            "trace": trace
        }

        writer = get_stream_writer()
        req = QuestionRequest(**request_data)
        resp: Iterator[AnswerResponse] = answer_question(req)

        full_hyde_query = ""
        for chunk in resp:
            try:
                parsed_chunk = json.loads(chunk.get("answer"), strict=False)
                hyde_query_chunk = parsed_chunk.get("hyde_query", "")
                new_content = hyde_query_chunk.removeprefix(full_hyde_query) 
            except (KeyError, json.JSONDecodeError) as e:
                raise ValueError(f"Failed to parse hyde query from chunk: {str(e)}")
            writer({"hyde_chunk": new_content})
            full_hyde_query += new_content
        writer({"hyde_chunk_end": ""})

        log_debug(trace, Debug(
            module="hypothetical_document_embeddings",
            message=execution_time_info(
                function_name="hypothetical_document_embeddings",
                description="Successfully generated hypothetical document using HYDE technique",
                status="END"
            )
        ))
        
        # Build retriever context with only required fields for retrieval
        retriever_context = {
            "messages": [state["messages"][-1]],  # Only the last message with productSpecialtyKey
            "HYDEContextGetterInput": {
                "input_string": full_hyde_query
            },
            "trace": state.get("trace", {"id": "unknown", "function": "hypothetical_document_embeddings"})
        }
        
        # Get context nodes using private retriever function
        context_nodes = await _hyde_retriever(retriever_context)

        return {
            "HYDEContextGetterInput": {
                "input_string": full_hyde_query
            },
            "context_nodes": context_nodes
        }

    except Exception as e:
        log_error(trace, Error(
            module="query_enrichment_hyde_rag",
            code=1001,
            description=f"An error occurred during hypothetical document embeddings: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e


async def _hyde_retriever(state: State):
    trace = state.get("trace", {"id": "unknown", "function": "_hyde_retriever"})
    
    log_debug(trace, Debug(
        module="hyde_retriever",
        message=execution_time_info(
            function_name="_hyde_retriever",
            description="Execute retrieval for HYDE query",
            status="START"
        )
    ))
    
    bucket, directory = state["messages"][-1].content["productSpecialtyKey"]
    
    hyde_retriever_params = fetch_service_specific_configs(
        trace=trace,
        module_name="orchestrator",
        bucket_name=bucket,
        directory_name=directory,
        config_names=["hyde retriever params"] 
    )[0]
    
    required_params = {
        "max context words": None,
        "top k": None,
        "embedding model": None,
        "collection name": None,
    }

    for item in hyde_retriever_params:
        name = item["name"]
        if name in required_params:
            if name in ["max context words", "top k"]:
                required_params[name] = int(item["value"])
            else:
                required_params[name] = item["value"]

    missing = [name for name, value in required_params.items() if value is None]
    if missing:
        raise ValueError(f"Required parameter(s) {', '.join(missing)} not found in hyde retriever params")

    retriever_input = {
        "input_string": state["HYDEContextGetterInput"]["input_string"],
        "max_context_words": required_params["max context words"],
        "collection_name": required_params["collection name"],
        "embedding_model": required_params["embedding model"],
        "top_k": required_params["top k"],
        "productSpecialtyKey": f"{bucket}/{directory}"
    }
    
    context_nodes = (await call_retriever(retriever_input)).get("context_nodes")
    log_debug(trace, Debug(
        module="hyde_retriever",
        message=execution_time_info(
            function_name="_hyde_retriever",
            description="Successfully executed retrieval for HYDE query",
            status="END"
        )
    ))
    return context_nodes