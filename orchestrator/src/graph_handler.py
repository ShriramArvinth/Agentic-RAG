import json
from typing import AsyncIterator
from langgraph.graph.state import CompiledStateGraph
from ai_search.retriever_logic import WeaviateRetriever

from src.error_logger import Error, Severity, log_error
from src.query_enrichment_hyde_rag import (
    message_item,
    build_query_enrichment_hyde_rag_graph
)
from src.fetch_configs import fetch_initial_config

class FinalOutputError(Exception):
    """Custom exception for issues with the final output structure or content."""
    pass

def init_graph() -> CompiledStateGraph:
    """Initializes and compiles the LangGraph state graph."""
    # Use the graph builder from the query_enrichment_hyde_rag module
    return build_query_enrichment_hyde_rag_graph()

async def get_graph_result(graph_instance: CompiledStateGraph, query: str, productSpecialtyKey: str) -> AsyncIterator[tuple[str, str]]:
    """
    Executes the provided compiled graph instance with the given query and productSpecialtyKey,
    and produces the results in three types of chunks: 'retrieved_chunks', 'followups', and 'answer_chunk'.
    """
    try:

        bucket_name_map = {
            "tes": "tes-configs"
        }

        key_parts = productSpecialtyKey.split('/', 1)
        if len(key_parts) < 2:
            raise ValueError(f"Invalid productSpecialtyKey format: '{productSpecialtyKey}'. Expected 'bucket_name/directory_name'.")
        bucket_name, directory_name = key_parts
        bucket_name = bucket_name_map.get(bucket_name)

        config_content_str = fetch_initial_config(bucket_name, directory_name)
        parsed_configs = json.loads(config_content_str)

        graph_input = {
            "messages": [
                message_item(
                    type="user_input",
                    content={
                        "query": query,
                        "productSpecialtyKey": (bucket_name, directory_name),
                        "config": parsed_configs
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
                elif "followup_service" in data:
                    followups = data["followup_service"].get("messages")[-1].content.get("questions")
                    event = "followups"
                    payload = {"followups": followups}
                    yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
            if stream_mode == "custom":
                answer_chunk = data["answer_chunk"]
                event = "answer_chunk"
                payload = {"answer_chunk": answer_chunk}
                yield f"event: {event}\ndata: {json.dumps(payload)}\n\n"
        # messages = final_graph_state["messages"]

        # if not isinstance(messages, list):
        #     raise FinalOutputError("The value for 'messages' in final graph state is not a list.")
        # if not messages:
        #     raise FinalOutputError("The 'messages' list in the final graph state is empty.")

        # last_message = messages[-1]
        # if last_message.type != "followup_response":
        #     raise FinalOutputError(
        #         f"Expected 'followup_response' from the last message, but received type '{last_message.type}'."
        #     )
        # if not hasattr(last_message, 'content'):
        #     raise FinalOutputError("The last message in 'messages' does not have a 'content' attribute.")
        # if not isinstance(last_message.content, dict):
        #     raise FinalOutputError("The 'content' of the last message is not a dictionary.")
        # if "questions" not in last_message.content:
        #     raise FinalOutputError(
        #         "The content of the 'followup_response' message is missing the 'questions' key."
        #     )

        # followups = last_message.to_dict()

        # # Find the answer message
        # answer = next(
        #     (message.to_dict() for message in messages if message.type == "answer_response"),
        #     None
        # )
        # if answer is None:
        #     raise FinalOutputError(
        #         f"No 'answer_response' message found in the final graph state. Available message types: {[msg.type for msg in messages]}"
        #     )

        # retrieved_chunks = next(
        #     (message.to_dict() for message in messages if message.type == "all_chunks"),
        #     None
        # )
        # if retrieved_chunks is None:
        #     raise FinalOutputError(
        #         f"No 'retriever_response' message found in the final graph state. Available message types: {[msg.type for msg in messages]}"
        #     )
          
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
