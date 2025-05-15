import traceback
import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from contextlib import asynccontextmanager
from langgraph.graph import StateGraph, START, END

from query_enrichment_rag import retriever_service, answer_service, prompt_constructor_service, query_enrichment, State, message_item

compiled_graph = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    
    global compiled_graph

    graph_builder = StateGraph(State)
    graph_builder.add_node("query_enrichment", query_enrichment)
    graph_builder.add_node("retriever_service", retriever_service)
    graph_builder.add_node("prompt_constructor_service", prompt_constructor_service)
    graph_builder.add_node("answer_service", answer_service)

    graph_builder.add_edge(START, "query_enrichment")
    graph_builder.add_edge("query_enrichment", "retriever_service")
    graph_builder.add_edge("retriever_service", "prompt_constructor_service")
    graph_builder.add_edge("prompt_constructor_service", "answer_service")
    graph_builder.add_edge("answer_service", END)

    compiled_graph = graph_builder.compile()
    
    yield

    print("Shutting down...")

app = FastAPI(lifespan=lifespan)

class QuestionRequest(BaseModel):
    query: str

# run the graph
def get_graph_result(query: str) -> dict:

    try:
        found_answer_service = False
        for step_output in compiled_graph.stream(
                input = {
                    "messages": [
                        message_item(
                            type="user_input",
                            content={
                                "query": query,  # Keep as "query" internally to match orchestrate.py
                            }
                        )
                    ]
                },
                stream_mode="updates"
            ):
            if "answer_service" in step_output:
                found_answer_service = True 
                node_result = step_output["answer_service"]
                message: message_item = node_result["messages"][-1]
                if message.type == "answer_error":
                    raise Exception(f"Answer service did not produce a result: {message.content['error']}")
                message_dict = message.to_dict()
                return message_dict

        if not found_answer_service:
            raise Exception("Answer service node output not found in the graph's stream.")

    except Exception as e:
        print(traceback.format_exc())
        error_message = {'error': f'Error processing query: {str(e)}'}
        return error_message

@app.post("/query")
async def query_endpoint(request: QuestionRequest): 

    try:
        result = get_graph_result(request.query)

        if isinstance(result, dict) and 'error' in result:
            status_code = 500
            return JSONResponse(content=result, status_code=status_code)
        else:
            return result["content"]

    except Exception as e:
        # Handle unexpected exceptions even though there should be none as everything is already handled in get_graph_result
        error_message = {'error': f'Unexpected error occurred: {str(e)}'}
        return JSONResponse(content=error_message, status_code=500)


if __name__ == "__main__":

    uvicorn.run("serve_graph:app", host="0.0.0.0", port=8001, reload=True)