import json
from typing import AsyncIterator
from langgraph.graph.state import CompiledStateGraph
from src.error_logger import Error, Severity, log_error, Info, log_info
from pydantic import BaseModel
from typing import Optional
from src.query_enrichment_hyde_rag import (
    message_item,
    build_query_enrichment_hyde_rag_graph
)
from shared_kernel.fetch_configs import fetch_initial_config
from src.query_enrichment_hyde_rag.utils import log_start, log_end

class querycontent(BaseModel):
    questionNo: str
    question: str
    answer: str
    followupQuestions: list[str]

class additionalActions(BaseModel):
    askadoctor: Optional[bool] = False

class askquery(BaseModel):
    userId: str
    timestamp: str
    enable_dummy_response: bool
    productSpecialtyKey: str
    queries: list[querycontent]
    followups_enabled: Optional[bool] = False
    chatTitle_enabled: Optional[bool] = False
    additionalActions: additionalActions

class FinalOutputError(Exception):
    """Custom exception for issues with the final output structure or content."""
    pass

def init_graph() -> CompiledStateGraph:
    """Initializes and compiles the LangGraph state graph."""
    # Use the graph builder from the query_enrichment_hyde_rag module
    log_start("log_info", "Calling log_info for LangGraph state graph initialization")
    log_info(Info(
        module="graph_handler",
        message="Initializing LangGraph state graph"
    ))
    log_end("log_info", "Finished log_info for LangGraph state graph initialization")
    
    graph = build_query_enrichment_hyde_rag_graph()
    
    log_start("log_info", "Calling log_info for LangGraph state graph successfully initialized")
    log_info(Info(
        module="graph_handler",
        message="LangGraph state graph successfully initialized"
    ))
    log_end("log_info", "Finished log_info for LangGraph state graph successfully initialized")
    
    return graph

async def get_graph_result(graph_instance: CompiledStateGraph, query: str, productSpecialtyKey: str, followups_enabled: bool, chatTitle_enabled: bool, additionalActions: additionalActions) -> AsyncIterator[tuple[str, str]]:
    try:

        bucket_name_map = {
            "tes": "tes-configs"
        }

        key_parts = productSpecialtyKey.split('/', 1)
        if len(key_parts) < 2:
            raise ValueError(f"Invalid productSpecialtyKey format: '{productSpecialtyKey}'. Expected 'bucket_name/directory_name'.")
        bucket_name, directory_name = key_parts
        bucket_name = bucket_name_map.get(bucket_name)

        parsed_configs = fetch_initial_config(bucket_name, directory_name)        

        graph_input = {
            "messages": [
                message_item(
                    type="user_input",
                    content={
                        "query": query,
                        "productSpecialtyKey": (bucket_name, directory_name),
                        "config": parsed_configs,
                        "request_configs": {
                            "additionalActions": additionalActions.model_dump(),
                            "followups": followups_enabled,
                            "chatTitle": chatTitle_enabled
                        }
                    }
                )
            ],
        }

        # Use the passed graph_instance
        graph_stream = graph_instance.astream(
            input=graph_input,
            stream_mode=["updates", "custom"]
        )

        async for stream_mode, data in graph_stream:
            if stream_mode == "updates":
                if "combiner" in data:
                    all_chunks = data["combiner"].get("messages")[-1].content.get("chunks")
                    event = "retrieved_chunks"
                    payload = {"retrieved_chunks": all_chunks}
                    yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
            elif stream_mode == "custom":
                if "hyde_chunk" in data:
                    hyde_chunk = data["hyde_chunk"]
                    event = "hyde_chunk"
                    payload = {"hyde_chunk": hyde_chunk}
                    yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
                elif "hyde_chunk_end" in data:
                    event = "hyde_chunk_end"
                    payload = {"hyde_chunk_end": ""}
                    yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
                elif "qe_chunk_end" in data:
                    event = "qe_chunk_end"
                    payload = {"qe_chunk_end": ""}
                    yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
                elif "qe_chunk" in data:
                    enriched_chunk = data["qe_chunk"]
                    event = "qe_chunk"
                    payload = {"qe_chunk": enriched_chunk}
                    yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
                elif "answer_chunk" in data:
                    answer_chunk = data["answer_chunk"]
                    event = "answer_chunk"
                    payload = {"answer_chunk": answer_chunk}
                    yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
                elif "followups" in data:
                    event = "followups"
                    payload = data
                    yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
                elif "chat_title" in data:
                    event = "chat_title"
                    payload = data
                    yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
                elif "askadoctor" in data:
                    event = "askadoctor"
                    payload = data
                    yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
          
    except FinalOutputError as foe:
        log_error(Error(
            module="graph_handler", # Updated module name
            code=2001,
            description=f"Error validating final graph output: {str(foe)}",
            exception=foe
        ), Severity.ERROR)
        event = "error"
        payload = {'error': f'Graph result validation failed: {str(foe)}'}
        yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"

    except Exception as e:
        log_error(Error(
            module="graph_handler", # Updated module name
            code=2002,
            description=f"An unhandled exception occurred during graph execution or result processing",
            exception=e
        ), Severity.ERROR)
        event = "error"
        payload = {'error': 'Graph execution failed'}
        yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
