import sys
from pathlib import Path
sys.path[0] = str(Path(__file__).parent.parent)
print(sys.path[0])

import uvicorn
import os
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from src.query_enrichment_hyde_rag.utils import log_start, log_end
from typing import Optional
from langgraph.graph.state import CompiledStateGraph
from ai_search.singleton import get_singleton_retriever
from fastapi.responses import StreamingResponse
from src.graph_handler import get_graph_result, init_graph, askquery
from shared_kernel.fetch_configs import initialize_configs
from shared_kernel.error_logger import Error, Severity, log_error, Info, log_info
from dotenv import load_dotenv

load_dotenv()

compiled_graph: Optional[CompiledStateGraph] = None

def verify_api_key(x_api_key: str = Header(...)):
    """
    Verify the API key from the x-api-key header against the environment variable.
    """
    expected_api_key = os.getenv("RAG_API_KEY")
    if not expected_api_key:
        log_error(Error(
            module="serve_graph",
            code=4001,
            description="API_KEY environment variable not set",
            exception=None
        ), Severity.ERROR)
        raise HTTPException(status_code=500, detail="Server configuration error")
    
    if x_api_key != expected_api_key:
        log_error(Error(
            module="serve_graph",
            code=4002,
            description=f"Invalid API key provided",
            exception=None
        ), Severity.WARNING)
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    return True

@asynccontextmanager
async def lifespan(app: FastAPI):
    global compiled_graph

    # Initialize the application components
    compiled_graph = init_graph()
    initialize_configs()
    #create a singleton instance of AiSearch retriever during start
    ai_search_retriever = await get_singleton_retriever()
    
    # Log successful initialization
    log_start("log_info", "Calling log_info for orchestrator service initialization")
    log_info(Info(
        module="serve_graph",
        message="Orchestrator service initialized successfully"
    ))
    log_end("log_info", "Finished log_info for orchestrator service initialization")
    
    yield

    ai_search_retriever = await get_singleton_retriever()
    await ai_search_retriever.close_client()
    print("Shutting down...")

app = FastAPI(lifespan=lifespan)


@app.post("/query")
async def query_endpoint(request: askquery, auth: bool = Depends(verify_api_key)):
    global compiled_graph
    try:
        # Log the incoming request
        log_start("log_info", f"Calling log_info for query request: {request.productSpecialtyKey}")
        log_info(Info(
            module="serve_graph",
            message=f"Processing query request for productSpecialtyKey: {request.productSpecialtyKey}"
        ))
        log_end("log_info", f"Finished log_info for query request: {request.productSpecialtyKey}")
        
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


@app.get("/health")
async def health_check():
    # Log health check
    log_start("log_info", "Calling log_info for health check endpoint")
    log_info(Info(
        module="serve_graph",
        message="Health check endpoint called"
    ))
    log_end("log_info", "Finished log_info for health check endpoint")
    return {"status": "healthy", "service": "orchestrator"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)