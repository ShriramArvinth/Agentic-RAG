import sys
from pathlib import Path
sys.path[0] = str(Path(__file__).parent.parent)
print(sys.path[0])

import traceback
import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from contextlib import asynccontextmanager
from langgraph.graph import StateGraph, START, END
from src.error_logger import Error, Severity, log_error

from src.query_enrichment_hyde_rag.node_defs import retriever_service, answer_service, prompt_constructor_service, hypothetical_document_embeddings, query_enrichment, combine_hyde_and_enriched_query, State, message_item

compiled_graph = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    
    global compiled_graph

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

    compiled_graph = graph_builder.compile()
    
    yield

    print("Shutting down...")

app = FastAPI(lifespan=lifespan)

class QuestionRequest(BaseModel):
    query: str
    specialty: str

class FinalOutputError(Exception):
    """Custom exception for issues with the final output structure or content."""
    pass

def get_graph_result(query: str, specialty: str) -> dict:
    try:
        graph_input = {
            "messages": [
                message_item(
                    type="user_input",
                    content={
                        "query": query,
                        "specialty": specialty
                    }
                )
            ]
        }

        final_graph_state = compiled_graph.invoke(input=graph_input)

        messages = final_graph_state["messages"]

        # handle all possible exception cases for the final answer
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

        # get the retrieved chunks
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
            module="serve_graph",
            code=2001,
            description=f"Error validating final graph output: {str(foe)}",
            excpetion=foe
        ), Severity.ERROR)
        return {'error': f'Graph result validation failed: {str(foe)}'}

    except Exception as e:
        log_error(Error(
            module="serve_graph",
            code=2002,
            description=f"An unhandled exception occurred during graph execution or result processing",
            excpetion=e
        ), Severity.ERROR)
        return {'error': f'Graph execution failed'}

@app.post("/query")
async def query_endpoint(request: QuestionRequest):
    result = get_graph_result(
        request.query,
        request.specialty
    )

    if not isinstance(result, dict):
        log_error(Error(
            module="serve_graph",
            code=2003,
            description=f"get_graph_result did not return a dictionary. received type: {type(result)}",
            excpetion=TypeError(f"Expected dict but got {type(result)}")
        ), Severity.CRITICAL)
        return JSONResponse(
            content={'error': 'internal server error: unexpected response format from processing layer.'},
            status_code=500
        )

    if 'error' in result:
        return JSONResponse(content=result, status_code=500)  


    return {
        "answer": result["answer"]["content"]["answer"],
        "retriever": result["retrieved_chunks"]["content"]["chunks"]
    }


if __name__ == "__main__":

    uvicorn.run(app, host="0.0.0.0", port=8001)