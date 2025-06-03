import json
from typing import Optional

from langgraph.graph import StateGraph, START, END
from langgraph.graph.state import CompiledStateGraph

from src.error_logger import Error, Severity, log_error
from src.query_enrichment_hyde_rag.node_defs import (
    retriever_service,
    answer_service,
    prompt_constructor_service,
    hypothetical_document_embeddings,
    query_enrichment,
    combine_hyde_and_enriched_query,
    State,
    message_item
)
from src.fetch_configs import fetch_initial_config

class FinalOutputError(Exception):
    """Custom exception for issues with the final output structure or content."""
    pass

def init_graph() -> CompiledStateGraph:
    """Initializes and compiles the LangGraph state graph."""
    graph_builder = StateGraph(State)
    graph_builder.add_node("hypothetical_document_embeddings", hypothetical_document_embeddings)
    graph_builder.add_node("query_enrichment", query_enrichment)
    graph_builder.add_node("combine_hyde_and_enriched_query", combine_hyde_and_enriched_query)
    graph_builder.add_node("retriever_service", retriever_service)
    graph_builder.add_node("prompt_constructor_service", prompt_constructor_service)
    graph_builder.add_node("answer_service", answer_service)

    graph_builder.add_edge(START, "hypothetical_document_embeddings")
    graph_builder.add_edge(START, "query_enrichment")
    graph_builder.add_edge("hypothetical_document_embeddings", "combine_hyde_and_enriched_query")
    graph_builder.add_edge("query_enrichment", "combine_hyde_and_enriched_query")
    graph_builder.add_edge("combine_hyde_and_enriched_query", "retriever_service")
    graph_builder.add_edge("retriever_service", "prompt_constructor_service")
    graph_builder.add_edge("prompt_constructor_service", "answer_service")
    graph_builder.add_edge("answer_service", END)

    compiled_graph_obj = graph_builder.compile()
    print("Graph compiled successfully.")
    return compiled_graph_obj

def get_graph_result(graph_instance: CompiledStateGraph, query: str, productSpecialtyKey: str) -> dict:
    """
    Executes the provided compiled graph instance with the given query and productSpecialtyKey,
    and processes the result.
    """
    try:
        key_parts = productSpecialtyKey.split('/', 1)
        if len(key_parts) < 2:
            raise ValueError(f"Invalid productSpecialtyKey format: '{productSpecialtyKey}'. Expected 'bucket_name/directory_name'.")
        bucket_name, directory_name = key_parts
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
        final_graph_state = graph_instance.invoke(input=graph_input)

        messages = final_graph_state["messages"]

        if not isinstance(messages, list):
            raise FinalOutputError("The value for 'messages' in final graph state is not a list.")
        if not messages:
            raise FinalOutputError("The 'messages' list in the final graph state is empty.")

        last_message = messages[-1]
        if last_message.type != "answer_response":
            raise FinalOutputError(
                f"Expected 'answer_response' from the last message, but received type '{last_message.type}'."
            )
        if not hasattr(last_message, 'content'):
            raise FinalOutputError("The last message in 'messages' does not have a 'content' attribute.")
        if not isinstance(last_message.content, dict):
            raise FinalOutputError("The 'content' of the last message is not a dictionary.")
        if "answer" not in last_message.content:
            raise FinalOutputError(
                "The content of the 'answer_response' message is missing the 'answer' key."
            )

        answer = last_message.to_dict()

        retrieved_chunks = next(
            (message.to_dict() for message in messages if message.type == "retriever_response"),
            None
        )
        if retrieved_chunks is None:
            raise FinalOutputError(
                f"No 'retriever_response' message found in the final graph state. Available message types: {[msg.type for msg in messages]}"
            )
          
        return {
           "answer": answer,
           "retrieved_chunks": retrieved_chunks,
        }

    except FinalOutputError as foe:
        log_error(Error(
            module="graph_handler", # Updated module name
            code=2001,
            description=f"Error validating final graph output: {str(foe)}",
            excpetion=foe
        ), Severity.ERROR)
        return {'error': f'Graph result validation failed: {str(foe)}'}

    except Exception as e:
        log_error(Error(
            module="graph_handler", # Updated module name
            code=2002,
            description=f"An unhandled exception occurred during graph execution or result processing",
            excpetion=e
        ), Severity.ERROR)
        return {'error': f'Graph execution failed'}
