import sys
from pathlib import Path
sys.path[0] = str(Path(__file__).parent.parent)
# Path setup complete

import uvicorn
import os
from shared_kernel.singleton_store import singleton_subdomain_graphs
from src.query_enrichment_hyde_rag.graph_builder import build_graphs
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from ai_search.singleton import get_singleton_retriever
from fastapi.responses import StreamingResponse
from src.graph_handler import get_graph_result, askquery, TestRetrieverRequest
from shared_kernel.fetch_configs import initialize_configs
from shared_kernel.error_logger import Error, Severity, log_error, Info, log_info
from pydantic import BaseModel
from ai_search.retrieve import AiSearch, QueryRequest, QueryItem

import json
import uuid
from dotenv import load_dotenv

load_dotenv()

def verify_api_key(x_api_key: str = Header(...)):
    """
    Verify the API key from the x-api-key header against the environment variable.
    """
    # Create a trace for this function - since it's not from main request flow
    trace = {"id": str(uuid.uuid4()), "function": "verify_api_key"}
    
    expected_api_key = os.getenv("RAG_API_KEY")
    if not expected_api_key:
        log_error(trace, Error(
            module="serve_graph",
            code=4001,
            description="API_KEY environment variable not set",
            exception=None
        ), Severity.ERROR)
        raise HTTPException(status_code=500, detail="Server configuration error")
    
    if x_api_key != expected_api_key:
        log_error(trace, Error(
            module="serve_graph",
            code=4002,
            description=f"Invalid API key provided",
            exception=None
        ), Severity.WARNING)
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    return True

@asynccontextmanager
async def lifespan(app: FastAPI):

    global startup_configs
    # Create trace for startup
    trace = {"id": str(uuid.uuid4()), "function": "lifespan_startup"}
    
    # Load startup_configs once at startup
    config_path = Path(__file__).parent.parent / "secrets" / "startup_configs.json"
    with open(config_path, "r") as f:
        startup_configs = json.load(f)

    # Initialize the application components
    initialize_configs(trace, startup_configs)
    build_graphs(trace, startup_configs)

    #create a singleton instance of AiSearch retriever during start
    ai_search_retriever = await get_singleton_retriever()

    # Log successful initialization
    log_info(trace, Info(
        module="serve_graph",
        message="Orchestrator service initialized successfully"
    ))
    
    yield

    ai_search_retriever = await get_singleton_retriever()
    await ai_search_retriever.close_client()
    print("Shutting down...")

app = FastAPI(lifespan=lifespan)

@app.post("/query")
async def query_endpoint(request: askquery, auth: bool = Depends(verify_api_key)):
    # Generate trace ID for this request
    trace = {"id": str(uuid.uuid4()), "endpoint": "/query", "productSpecialtyKey": request.productSpecialtyKey}
    
    try:
        # Log the incoming request
        log_info(trace, Info(
            module="serve_graph",
            message=f"Processing query request for productSpecialtyKey: {request.productSpecialtyKey}"
        ))

        # Get the correct graph for this productSpecialtyKey
        specialty_key = request.productSpecialtyKey
        config_value = startup_configs[specialty_key]

        graph_instance = singleton_subdomain_graphs.get(config_value)
        if graph_instance is None:
            raise Exception(f"No graph found for config value '{config_value}' (productSpecialtyKey: {specialty_key})")

        result = get_graph_result(
            trace=trace,
            graph_instance=graph_instance,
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
        log_error(
            trace,
            Error(
                module="serve_graph",
                code=3001,
                description=f"Exception in /query endpoint: {str(e)}",
                exception=e
            ),
            Severity.ERROR
        )
        return JSONResponse(status_code=500, content={"error": "Internal server error"})


@app.post("/test_retriever")
async def test_retriever_endpoint(request: TestRetrieverRequest):
    # Generate trace ID for this request
    trace = {"id": str(uuid.uuid4()), "endpoint": "/test_retriever"}
    
    try:
        # Log the incoming request
        log_info(trace, Info(
            module="serve_graph",
            message=f"Processing test retriever request for query: {request.query[:50]}... in collection: {request.collection_name}"
        ))

        # Create AiSearch instance
        model_dir = str(Path(__file__).parent.parent / 'models')
        ai_search_instance = AiSearch(model_dir=model_dir)
        
        # Create QueryRequest with simple parameters for testing
        query_item = QueryItem(
            query=request.query,
            max_context_words=500,  # Fixed reasonable value for testing
            top_k=5,               # Fixed reasonable value for testing
            collection_name=request.collection_name,
            embedding_model="pubmedbert-base-embeddings"  # Default embedding model
        )
        
        query_request = QueryRequest(
            queries=[query_item],
            productSpecialtyKey="tes/test"  # Simple test product specialty key
        )
        
        # Execute the retrieval
        results = await ai_search_instance.retrieve_chunks(query_request, trace)
        
        # Log success
        log_info(trace, Info(
            module="serve_graph",
            message=f"Test retriever completed successfully. Found {len(results)} result groups."
        ))
        
        # Return simple success response with basic info
        response_data = {
            "status": "success",
            "query": request.query,
            "collection_name": request.collection_name,
            "results_count": len(results),
            "first_result_nodes": len(results[0]["nodes"]) if results and results[0] else 0,
            "trace_id": trace["id"]
        }
        
        return JSONResponse(content=response_data)
        
    except Exception as e:
        log_error(
            trace,
            Error(
                module="serve_graph",
                code=3002,
                description=f"Exception in /test_retriever endpoint: {str(e)}",
                exception=e
            ),
            Severity.ERROR
        )
        return JSONResponse(status_code=500, content={"error": "Internal server error", "trace_id": trace["id"]})

@app.get("/health")
async def health_check():
    # Create trace for health check
    trace = {"id": str(uuid.uuid4()), "endpoint": "/health"}
    
    # Log health check
    log_info(trace, Info(
        module="serve_graph",
        message="Health check endpoint called"
    ))
    return {"status": "healthy", "service": "orchestrator"}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)