import sys
from pathlib import Path
sys.path[0] = str(Path(__file__).parent.parent)
print(sys.path[0])

import uvicorn
import json
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from contextlib import asynccontextmanager
from src.error_logger import Error, Severity, log_error
from typing import Optional
from langgraph.graph.state import CompiledStateGraph
from ai_search.retriever_logic import WeaviateRetriever

from src.graph_handler import get_graph_result, init_graph

compiled_graph: Optional[CompiledStateGraph] = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global compiled_graph
    global vector_store

    vector_store = WeaviateRetriever()
    await vector_store.initialize_client()
    compiled_graph = init_graph()
    
    yield

    await vector_store.close_client()
    print("Shutting down...")

app = FastAPI(lifespan=lifespan)

class QuestionRequest(BaseModel):
    query: str
    productSpecialtyKey: str


@app.post("/query")
async def query_endpoint(request: QuestionRequest):
    global compiled_graph

    result = await get_graph_result(
        compiled_graph, # Pass the graph instance
        vector_store, # Pass the vector store instance
        request.query,
        request.productSpecialtyKey
    )

    if not isinstance(result, dict):
        log_error(Error(
            module="serve_graph",
            code=2003,
            description=f"get_graph_result did not return a dictionary. received type: {type(result)}",
            exception=TypeError(f"Expected dict but got {type(result)}")
        ), Severity.CRITICAL)
        return JSONResponse(
            content={'error': 'internal server error: unexpected response format from processing layer.'},
            status_code=500
        )

    if 'error' in result:
        return JSONResponse(content=result, status_code=500)  


    return {
        "answer": result["answer"]["content"]["answer"],
        "retriever": result["retrieved_chunks"]["content"]["chunks"],
        "followups": result["followups"]["content"]["questions"]
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)