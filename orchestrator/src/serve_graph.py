import sys
from pathlib import Path
sys.path[0] = str(Path(__file__).parent.parent)
print(sys.path[0])

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from src.error_logger import Error, Severity, log_error
from typing import Optional
from langgraph.graph.state import CompiledStateGraph
from ai_search.singleton import get_singleton_retriever
from fastapi.responses import StreamingResponse
from src.graph_handler import get_graph_result, init_graph, askquery

compiled_graph: Optional[CompiledStateGraph] = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global compiled_graph

    compiled_graph = init_graph()
    # Initialize connection pool during startup
    ai_search_retriever = await get_singleton_retriever()
    yield

    # Close connection pool on shutdown
    ai_search_retriever = await get_singleton_retriever()
    await ai_search_retriever.close_pool()
    print("Shutting down...")

app = FastAPI(lifespan=lifespan)


@app.post("/query")
async def query_endpoint(request: askquery):
    global compiled_graph
    try:
        result = get_graph_result(
            graph_instance=compiled_graph,  # Pass the graph instance
            query=request.queries[-1].question,
            productSpecialtyKey=request.productSpecialtyKey,
            followups_enabled=request.followups_enabled,
            chatTitle_enabled=request.chatTitle_enabled, 
            additionalActions=request.additionalActions
        )
        return StreamingResponse(
            content=result,
            media_type="application/json"
        )
    except Exception as e:
        log_error(Error(
            module="serve_graph",
            code=3001,
            description=f"Exception in /query endpoint: {str(e)}",
            exception=e
        ), Severity.ERROR)
        return JSONResponse(status_code=500, content={"error": "Internal server error"})


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)