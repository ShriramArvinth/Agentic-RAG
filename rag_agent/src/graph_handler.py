import os
import json
from typing import AsyncIterator, Optional, Tuple
from langgraph.graph.state import CompiledStateGraph
from shared_kernel.error_logger import Error, Severity, log_error
from pydantic import BaseModel
from src.query_enrichment_hyde_rag import (
    message_item
)
from langfuse.langchain import CallbackHandler

class querycontent(BaseModel):
    question: str
    questionNo: Optional[str] = None
    answer: Optional[str] = None
    followupQuestions: Optional[list[str]] = None

class actionItem(BaseModel):
    actionName: str
    actionDescription: str

class test_retriever(BaseModel):
    number_of_queries: int
    query: str
    collection_name: str

class askquery(BaseModel):
    productSpecialtyKey: str
    queries: list[querycontent]
    userId: Optional[str] = None
    timestamp: Optional[str] = None
    enable_dummy_response: Optional[bool] = None
    followups_enabled: Optional[bool] = None
    chatTitle_enabled: Optional[bool] = None
    additionalActions: Optional[list[actionItem]] = None

def handle_stream_event(stream_mode: str, data: dict) -> Optional[Tuple[str, dict]]:
    """Handle different stream events and return the event type and payload."""
    if stream_mode == "updates":
        if "rerank_chunks" in data:
            all_chunks = data["rerank_chunks"].get("messages")[-1].content.get("chunks")
            return "retrieved_chunks", {"retrieved_chunks": all_chunks}
    elif stream_mode == "custom":
        if "hyde_chunk" in data:
            return "hyde_chunk", {"hyde_chunk": data["hyde_chunk"]}
        elif "hyde_chunk_end" in data:
            return "hyde_chunk_end", {"hyde_chunk_end": ""}
        elif "qe_chunk_end" in data:
            return "qe_chunk_end", {"qe_chunk_end": ""}
        elif "qe_chunk" in data:
            return "qe_chunk", {"qe_chunk": data["qe_chunk"]}
        elif "answer_chunk" in data:
            return "answer_chunk", {"answer_chunk": data["answer_chunk"]}
        elif "followups" in data:
            return "followups", data
        elif "chat_title" in data:
            return "chat_title", data
        elif "additional_actions" in data:
            return "additional_actions", data
    return None

async def get_graph_result(trace: dict, langfuse_handler: CallbackHandler, graph_instance: CompiledStateGraph, query: str, productSpecialtyKey: str, followups_enabled: bool, chatTitle_enabled: bool, additionalActions: Optional[list[actionItem]]) -> AsyncIterator[tuple[str, str]]:
    try:
        # Load the startup_configs.json file
        config_path = os.path.join(os.path.dirname(__file__), '../secrets/startup_configs.json')
        with open(config_path, 'r') as f:
            startup_configs = json.load(f)

        # Use productSpecialtyKey as the key to get the value
        bucket_name, directory_name = startup_configs.get(productSpecialtyKey).split('/', 1)

        graph_input = {
            "messages": [
                message_item(
                    type="user_input",
                    content={
                        "query": query,
                        "productSpecialtyKey": (bucket_name, directory_name),
                        "request_configs": {
                            "additionalActions": additionalActions,
                            "followups": followups_enabled,
                            "chatTitle": chatTitle_enabled
                        }
                    }
                )
            ],
            "trace": trace  # Pass trace to graph state
        }

        # Use the passed graph_instance
        # graph_stream = graph_instance.astream(
        #     input=graph_input,
        #     stream_mode=["updates", "custom"],
        #     config={
        #         "callbacks": [
        #             langfuse_handler
        #         ]
        #     }
        # )
        graph_stream = graph_instance.astream(
            input=graph_input,
            stream_mode=["updates", "custom"],
        ) 

        async for stream_mode, data in graph_stream:
            result = handle_stream_event(stream_mode, data)
            if result:
                event, payload = result
                yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"

    except Exception as e:
        log_error(trace, Error(
            module="graph_handler",  # Updated module name
            code=2002,
            description=f"An unhandled exception occurred during graph execution or result processing",
            exception=e
        ), Severity.ERROR)
        event = "error"
        payload = {'error': 'Graph execution failed'}
        yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
