import json
from langchain.prompts import PromptTemplate
from .shared_types import State
from shared_kernel.utils import execution_time_info
from shared_kernel.error_logger import log_info, Info, log_error, Severity, Error, log_debug, Debug
from shared_kernel import ensure_trace
from shared_kernel.fetch_configs import fetch_service_specific_configs
from .common_retriever import call_retriever
from ai_answer.answer import QuestionRequest, AnswerResponse, answer_question_runnable
from langgraph.config import get_stream_writer
from typing import AsyncGenerator


async def query_enrichment(state: State) -> State:
    trace = ensure_trace(state.get("trace"), "query_enrichment")

    log_debug(trace, Debug(
        module="query_enrichment",
        message=execution_time_info(
            function_name="query_enrichment",
            description="Enrich user query using LLM for better retrieval",
            status="START"
        )
    ))
    try:
        assert state["messages"][-1].type == "user_input", f"Expected user_input but got {state['messages'][-1].type}"
        # Use the active query directly (no history expansion at this stage)
        query = state["messages"][-1].content.get("query", "")
        bucket, directory = state["messages"][-1].content["productSpecialtyKey"]

        medical_kb_base_info, query_enrichment_model, query_enrichment_prompt_template_str, condition_name = fetch_service_specific_configs(
            trace=trace,
            module_name="orchestrator",
            bucket_name=bucket,
            directory_name=directory,
            config_names=[
                "medical knowledge base details",
                "query enrichment model",
                "query enrichment prompt template",
                "condition name"
            ]
        )

        required_qe_model_params = {
            "model name": None,
            "model params": None,
        }

        for item in query_enrichment_model:
            name = item["name"]
            if name in required_qe_model_params:
                if name == "model params":
                    required_qe_model_params[name] = json.loads(item["value"])
                else:
                    required_qe_model_params[name] = item["value"]

        missing = [name for name, value in required_qe_model_params.items() if value is None]
        if missing:
            raise ValueError(f"Required parameter(s) {', '.join(missing)} not found in query enrichment model params")

        query_enrichment_prompt_template = PromptTemplate.from_template(query_enrichment_prompt_template_str)
        query_enrichment_prompt = query_enrichment_prompt_template.format(
            medical_kb_base_info=medical_kb_base_info,
            query=query,
            condition_name=condition_name
        )

        # Build conversation_history (same schema as answer_node) excluding active turn
        conversation_history = []
        all_qas = state["messages"][-1].content.get("all_queries_answers") or []
        if len(all_qas) > 1:
            for qa in all_qas[:-1]:
                if not isinstance(qa, dict):
                    continue
                q = qa.get("question")
                a = qa.get("answer") or ""
                if q:
                    conversation_history.append({"question": q, "answer": a})

        request_data = {
            "prompt_dict": {
                "system": "You are a helpful assistant",
                "user": query_enrichment_prompt
            },
            "productSpecialtyKey": f"{bucket}/{directory}",
            "model_name": required_qe_model_params["model name"],
            "model_configs": required_qe_model_params["model params"],
            "json_schema": {
                "title": "Enriched_Query_Schema",
                "description": "JSON schema for the enriched_query field in the response",
                "type": "object",
                "properties": {
                    "enriched_query": {"type": "string"}
                },
                "required": ["enriched_query"]
            },
            "stream": True,
            "trace": trace,
            "conversation_history": conversation_history  # always present, may be empty
        }
        writer = get_stream_writer()
        req = QuestionRequest(**request_data)
        # Invoke via Runnable to ensure LangChain/Langfuse captures a parent run (async invocation)
        resp = await answer_question_runnable.ainvoke(req)
        full_enriched_query = ""
        async for chunk in resp:
            try:
                parsed_chunk = json.loads(chunk.get("answer"), strict=False)
                enriched_query_chunk = parsed_chunk.get("enriched_query", "")
                new_content = enriched_query_chunk.removeprefix(full_enriched_query)
            except (KeyError, json.JSONDecodeError) as e:
                raise ValueError(f"Failed to parse enriched query from chunk: {str(e)}")
            writer({"qe_chunk": new_content})
            full_enriched_query += new_content
        writer({"qe_chunk_end": ""})

        log_debug(trace, Debug(
            module="query_enrichment",
            message=execution_time_info(
                function_name="query_enrichment",
                description="Successfully enriched query using LLM",
                status="END"
            )
        ))
        
        # Build retriever context with only required fields for retrieval
        retriever_context = {
            "messages": [state["messages"][-1]],  # Only the last message with productSpecialtyKey
            "QEContextGetterInput": {
                "input_string": full_enriched_query
            },
            # Propagate original trace so helper retriever does not emit missing-trace warning
        }
        
        # Get context nodes using private retriever function
        context_nodes = await _qe_retriever(retriever_context)

        return {
            "QEContextGetterInput": {
                "input_string": full_enriched_query
            },
            "context_nodes": context_nodes
        }

    except Exception as e:
        log_error(trace, Error(
            module="query_enrichment_hyde_rag",
            code=1002,
            description=f"An error occurred during query enrichment: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e


async def _qe_retriever(state: State):
    trace = ensure_trace(state.get("trace"), "_qe_retriever")
    log_debug(trace, Debug(
        module="qe_retriever",
        message=execution_time_info(
            function_name="_qe_retriever",
            description="Execute retrieval for enriched query",
            status="START"
        )
    ))
    
    bucket, directory = state["messages"][-1].content["productSpecialtyKey"]
    
    qe_retriever_params = fetch_service_specific_configs(
        trace=trace,
        module_name="orchestrator",
        bucket_name=bucket,
        directory_name=directory,
        config_names=["query enrichment retriever params"] 
    )[0]
    
    required_params = {
        "max context words": None,
        "top k": None,
        "embedding model": None,
        "collection name": None,
    }

    for item in qe_retriever_params:
        name = item["name"]
        if name in required_params:
            if name in ["max context words", "top k"]:
                required_params[name] = int(item["value"])
            else:
                required_params[name] = item["value"]

    missing = [name for name, value in required_params.items() if value is None]
    if missing:
        raise ValueError(f"Required parameter(s) {', '.join(missing)} not found in query enrichment retriever params")

    retriever_input = {
        "input_string": state["QEContextGetterInput"]["input_string"],
        "max_context_words": required_params["max context words"],
        "collection_name": required_params["collection name"],
        "embedding_model": required_params["embedding model"],
        "top_k": required_params["top k"],
        "productSpecialtyKey": f"{bucket}/{directory}"
    }
    
    context_nodes = (await call_retriever(retriever_input, trace)).get("context_nodes")
    log_debug(trace, Debug(
        module="qe_retriever",
        message=execution_time_info(
            function_name="_qe_retriever",
            description="Successfully executed retrieval for enriched query",
            status="END"
        )
    ))
    return context_nodes