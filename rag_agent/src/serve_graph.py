import sys
from pathlib import Path
sys.path[0] = str(Path(__file__).parent.parent)
from dotenv import load_dotenv
load_dotenv()

import uvicorn
import os
from shared_kernel.singleton_store import singleton_subdomain_graphs
from src.query_enrichment_hyde_rag.graph_builder import build_graphs
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from ai_search.singleton import get_singleton_retriever
from fastapi.responses import StreamingResponse
from src.graph_handler import get_graph_result, askquery, test_retriever
from shared_kernel.fetch_configs import initialize_configs
from shared_kernel.error_logger import Error, Severity, log_error, Info, log_info
from datetime import datetime
import asyncio
import logging
from pathlib import Path
import time
from typing import Any
import httpx
from llama_index.vector_stores.weaviate import WeaviateVectorStore
import weaviate
from weaviate.classes.init import AdditionalConfig, Timeout
from llama_index.core import VectorStoreIndex
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core.indices.vector_store.retrievers import (
    VectorIndexRetriever,
)
import json
import uuid
from langfuse.langchain import CallbackHandler
from langfuse import get_client

def verify_api_key(x_api_key: str = Header(...)):
    """
    Verify the API key from the x-api-key header against the environment variable.
    """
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
        ), Severity.WARN)
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    return True

@asynccontextmanager
async def lifespan(app: FastAPI):

    global startup_configs
    trace = {"id": str(uuid.uuid4()), "function": "lifespan_startup"}
    
    # initialize langfuse
    langfuse = get_client()
    if langfuse.auth_check():
        print("Initialized Langfuse client")
    else:
        print("Langfuse authentication failed. Please check your credentials and host.") 

    global langfuse_handler
    langfuse_handler = CallbackHandler()

    # Load startup_configs once at startup
    config_path = Path(__file__).parent.parent / "secrets" / "startup_configs.json"
    with open(config_path, "r") as f:
        startup_configs = json.load(f)

    # Initialize the application components
    initialize_configs(trace, startup_configs)
    build_graphs(trace, startup_configs)

    # create a singleton instance of AiSearch retriever during start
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
            message=(
                f"Processing query request productSpecialtyKey={request.productSpecialtyKey} "
                f"question={getattr(request.queries[-1], 'question', 'N/A') if getattr(request, 'queries', None) else 'N/A'}"
            )
        ))

        # Get the correct graph for this productSpecialtyKey
        specialty_key = request.productSpecialtyKey
        config_value = startup_configs[specialty_key]

        graph_instance = singleton_subdomain_graphs.get(config_value)
        if graph_instance is None:
            raise Exception(f"No graph found for config value '{config_value}' (productSpecialtyKey: {specialty_key})")

        result = get_graph_result(
            trace=trace,
            langfuse_handler=langfuse_handler,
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


@app.get("/health")
async def health_check():
    # Create trace for health check
    trace = {"id": str(uuid.uuid4()), "endpoint": "/health"}
    
    # Log health check
    log_info(trace, Info(
        module="serve_graph",
        message="Health check endpoint called"
    ))

    return { "status": "healthy", "service": "orchestrator" }


@app.get("/health/weaviate")
async def weaviate_health_check():
    """
    Check the health of the Weaviate client connection.
    
    Returns:
        JSON response with Weaviate connection status and details
    """
    trace = {"id": str(uuid.uuid4()), "endpoint": "/health/weaviate"}
    
    try:
        # Log health check attempt
        log_info(trace, Info(
            module="serve_graph",
            message="Weaviate health check endpoint called"
        ))
        
        # Get the singleton retriever instance
        ai_search_retriever = await get_singleton_retriever()
        
        # Check if client is initialized and connected
        if ai_search_retriever.weaviate_client is None:
            log_error(trace, Error(
                module="serve_graph",
                code=5001,
                description="Weaviate client is not initialized",
                exception=None
            ), Severity.WARN)
            return JSONResponse(
                status_code=503,
                content={
                    "status": "unhealthy",
                    "service": "weaviate",
                    "error": "Client not initialized",
                    "connected": False
                }
            )
        
        # Check connection status
        is_connected = ai_search_retriever.weaviate_client.is_connected()
        
        if not is_connected:
            log_error(trace, Error(
                module="serve_graph",
                code=5002,
                description="Weaviate client is not connected",
                exception=None
            ), Severity.WARN)
            return JSONResponse(
                status_code=503,
                content={
                    "status": "unhealthy",
                    "service": "weaviate",
                    "error": "Client not connected",
                    "connected": False
                }
            )
        
        # Connection is successful
        log_info(trace, Info(
            module="serve_graph",
            message="Weaviate client is connected and healthy"
        ))
        
        return JSONResponse(
            status_code=200,
            content={
                "status": "healthy",
                "service": "weaviate",
                "connected": True
            }
        )
    
          
    except Exception as e:
        log_error(trace, Error(
            module="serve_graph",
            code=5000,
            description=f"Weaviate health check failed: {str(e)}",
            exception=e
        ), Severity.ERROR)
        
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "service": "weaviate",
                "error": str(e),
                "connected": False
            }
        )

@app.get("/health/sample-condition")
async def sample_condition_check():
    specialty_key = "tes/sample-condition"
    trace = {"id": str(uuid.uuid4()), "endpoint": "/health/sample_condition", "productSpecialtyKey": specialty_key}

    try:
        # Log entry
        log_info(trace, Info(
            module="serve_graph",
            message=f"Sample condition health check called for specialty_key: {specialty_key}"
        ))

        # Validate startup configs quickly and obtain config
        if not isinstance(startup_configs, dict) or specialty_key not in startup_configs:
            raise Exception("sample specialty not configured")

        config_value = startup_configs[specialty_key]

        # Attempt to run the graph and verify it streams a non-error event
        graph_instance = singleton_subdomain_graphs.get(config_value)

        # Minimal query and flags for a lightweight run
        minimal_query = "health check"
        followups_enabled = False
        chatTitle_enabled = False
        additionalActions = None

        start_time = time.time()

        async def first_event():
            stream = get_graph_result(
                trace=trace,
                langfuse_handler=langfuse_handler,
                graph_instance=graph_instance,
                query=minimal_query,
                productSpecialtyKey=specialty_key,
                followups_enabled=followups_enabled,
                chatTitle_enabled=chatTitle_enabled,
                additionalActions=additionalActions
            )

            async for chunk in stream:
                # first SSE chunk
                event_name = None
                for line in chunk.splitlines():
                    if line.startswith("event:"):
                        event_name = line.split(":", 1)[1].strip()
                        break
                if event_name:
                    return event_name
            return None

        try:
            # Bound the health-run to a short timeout
            evt = await asyncio.wait_for(first_event(), timeout=7.0)
        except asyncio.TimeoutError:
            evt = None

        duration = time.time() - start_time

        if evt is None or evt == "error":
            log_error(trace, Error(
                module="serve_graph",
                code=5104,
                description=f"Graph health run failed (event: {evt})",
                exception=None
            ), Severity.ERROR)
            return JSONResponse(status_code=503, content={
                "status": "unhealthy",
                "service": "sample_condition",
                "specialty_key": specialty_key,
                "config_value": config_value,
                "graph_event": evt,
                "duration_sec": round(duration, 3)
            })

        # Success: we received a non-error event from the graph
        log_info(trace, Info(
            module="serve_graph",
            message=f"Sample condition graph ran successfully with first event '{evt}' in {duration:.3f}s"
        ))
        return {
            "status": "healthy",
            "service": "orchestrator"
        }

    except Exception as e:
        log_error(trace, Error(
            module="serve_graph",
            code=5103,
            description=f"Sample condition health check failed: {str(e)}",
            exception=e
        ), Severity.ERROR)
        return JSONResponse(status_code=500, content={
            "status": "unhealthy",
            "service": "sample_condition",
            "specialty_key": specialty_key,
            "error": str(e)
        })



@app.get("/health/litellm")
async def health_check_litellm():
    trace = {"id": str(uuid.uuid4()), "endpoint": "/health/litellm"}
    base = os.getenv("LITELLM_BASE_URL")
    if not base:
        log_error(trace, Error(
            module="serve_graph",
            code=5201,
            description="LITELLM_BASE_URL is not set",
            exception=None
        ), Severity.ERROR)
        return JSONResponse(status_code=500, content={
            "status": "unhealthy",
            "service": "litellm",
            "error": "LITELLM_BASE_URL is not configured"
        })

    # Require master key for authenticated litellm requests
    master_key = os.getenv("LITELLM_MASTER_KEY")
    if not master_key:
        log_error(trace, Error(
            module="serve_graph",
            code=5206,
            description="LITELLM_MASTER_KEY is not set",
            exception=None
        ), Severity.ERROR)
        return JSONResponse(status_code=500, content={
            "status": "unhealthy",
            "service": "litellm",
            "error": "LITELLM_MASTER_KEY is not configured"
        })

    # Normalize base URL (no trailing slash)
    base = base.rstrip('/')
    timeout = httpx.Timeout(5.0, read=5.0, connect=3.0)
    headers = {
        "x-litellm-api-key": master_key,
        "accept": "application/json",
    }
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            log_info(trace, Info(module="serve_graph", message="Checking litellm /health"))
            # Use longer timeout specifically for /health
            r_health = await client.get(
                f"{base}/health",
                headers=headers,
                timeout=httpx.Timeout(120.0, read=120.0, connect=3.0),
            )
            r_health.raise_for_status()
            health_json = r_health.json()
            unhealthy = health_json.get("unhealthy_endpoints", [])
            if isinstance(unhealthy, list) and len(unhealthy) == 0:
                health_ok = True
            else:
                health_ok = False
        except Exception as e:
            log_error(trace, Error(module="serve_graph", code=5202, description=f"/health check failed: {e}", exception=e), Severity.ERROR)
            return JSONResponse(status_code=503, content={
                "status": "unhealthy",
                "service": "litellm",
                "check": "health",
                "error": str(e)
            })

        try:
            log_info(trace, Info(module="serve_graph", message="Checking litellm /health/liveness"))
            r_live = await client.get(f"{base}/health/liveness", headers=headers)
            r_live.raise_for_status()
            # Expect plain text like "I'm alive!"
            text = r_live.text.strip().strip('"')
            liveness_ok = ("alive" in text.lower())
        except Exception as e:
            log_error(trace, Error(module="serve_graph", code=5203, description=f"/health/liveness check failed: {e}", exception=e), Severity.ERROR)
            return JSONResponse(status_code=503, content={
                "status": "unhealthy",
                "service": "litellm",
                "check": "liveness",
                "error": str(e)
            })

        try:
            log_info(trace, Info(module="serve_graph", message="Checking litellm /health/readiness"))
            r_ready = await client.get(f"{base}/health/readiness", headers=headers)
            r_ready.raise_for_status()
            ready_json = r_ready.json()
            readiness_ok = ready_json.get("status") == "healthy"
        except Exception as e:
            log_error(trace, Error(module="serve_graph", code=5204, description=f"/health/readiness check failed: {e}", exception=e), Severity.ERROR)
            return JSONResponse(status_code=503, content={
                "status": "unhealthy",
                "service": "litellm",
                "check": "readiness",
                "error": str(e)
            })

    overall_ok = all([health_ok, liveness_ok, readiness_ok])
    if overall_ok:
        log_info(trace, Info(module="serve_graph", message="litellm health checks passed"))
        return {"status": "healthy", "service": "litellm"}
    else:
        details = {
            "health": health_ok,
            "liveness": liveness_ok,
            "readiness": readiness_ok,
        }
        log_error(trace, Error(module="serve_graph", code=5205, description=f"litellm health checks failed: {details}", exception=None), Severity.WARN)
        return JSONResponse(status_code=503, content={
            "status": "unhealthy",
            "service": "litellm",
            "details": details
        })


@app.get("/health/langfuse")
async def health_check_langfuse():
    trace = {"id": str(uuid.uuid4()), "endpoint": "/health/langfuse"}
    base = os.getenv("LANGFUSE_HOST")
    if not base:
        log_error(trace, Error(
            module="serve_graph",
            code=5301,
            description="LANGFUSE_HOST is not set",
            exception=None
        ), Severity.ERROR)
        return JSONResponse(status_code=500, content={
            "status": "unhealthy",
            "service": "langfuse",
            "error": "LANGFUSE_HOST is not configured"
        })

    base = base.rstrip('/')
    timeout = httpx.Timeout(5.0, read=5.0, connect=3.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            log_info(trace, Info(module="serve_graph", message="Checking langfuse /health"))
            r_health = await client.get(f"{base}/api/public/health")
            r_health.raise_for_status()
            j_health = r_health.json()
            health_ok = j_health.get("status") == "OK"
        except Exception as e:
            log_error(trace, Error(module="serve_graph", code=5302, description=f"/health check failed: {e}", exception=e), Severity.ERROR)
            return JSONResponse(status_code=503, content={
                "status": "unhealthy",
                "service": "langfuse",
                "check": "health",
                "error": str(e)
            })

        try:
            log_info(trace, Info(module="serve_graph", message="Checking langfuse /ready"))
            r_ready = await client.get(f"{base}/api/public/ready")
            r_ready.raise_for_status()
            j_ready = r_ready.json()
            ready_ok = j_ready.get("status") == "OK"
        except Exception as e:
            log_error(trace, Error(module="serve_graph", code=5303, description=f"/ready check failed: {e}", exception=e), Severity.ERROR)
            return JSONResponse(status_code=503, content={
                "status": "unhealthy",
                "service": "langfuse",
                "check": "ready",
                "error": str(e)
            })

    if health_ok and ready_ok:
        log_info(trace, Info(module="serve_graph", message="langfuse health checks passed"))
        return {"status": "healthy", "service": "langfuse"}
    else:
        details = {"health": health_ok, "ready": ready_ok}
        log_error(trace, Error(module="serve_graph", code=5304, description=f"langfuse health checks failed: {details}", exception=None), Severity.WARN)
        return JSONResponse(status_code=503, content={
            "status": "unhealthy",
            "service": "langfuse",
            "details": details
        })


@app.post("/test_retriever")
async def test_retriever_timedifference(request: test_retriever):

    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper())
    logger = logging.getLogger(__name__)

    def create_weaviate_client1():
        logger.info("Starting to create Weaviate client")
        host = os.getenv("WEAVIATE_HOST")
        port = int(os.getenv("WEAVIATE_PORT"))
        grpc_port = int(os.getenv("WEAVIATE_GRPC_PORT"))
        client = weaviate.use_async_with_custom(
            http_host=host,
            http_port=port,
            http_secure=False,
            grpc_host=host,
            grpc_port=grpc_port,
            grpc_secure=False,
        )
        logger.info("Completed creating Weaviate client")
        return client

    def get_retriever(embedding_model: str, collection_name: str, model_dir: str) -> VectorIndexRetriever:
        logger.info("Starting to get retriever")
        vector_store = WeaviateVectorStore(weaviate_client=weaviate_client, index_name=collection_name)
        model_path = Path(model_dir) / embedding_model
        retriever: VectorIndexRetriever = VectorStoreIndex.from_vector_store(
            vector_store,
            embed_model=HuggingFaceEmbedding(str(model_path))
        ).as_retriever()
        retriever.similarity_top_k = 5
        return retriever

    weaviate_client = create_weaviate_client1()
    await weaviate_client.connect()

    try:
        retriever = get_retriever(
            embedding_model="pubmedbert-base-embeddings",
            collection_name=request.collection_name,
            model_dir="../models"
        )

        async def send_weaviate_request():
            start_time = time.time()
            await retriever.aretrieve(request.query)
            end_time = time.time()
            return end_time - start_time

        async def run_n_requests_within_one_second(n):
            tasks = []
            wall_start = time.time()
            interval = 1.0 / n
            for i in range(n):
                # Now, first query at 0.0s, second at 0.1s, ..., last at (n-1)*interval
                async def delayed_task(delay):
                    await asyncio.sleep(delay)
                    return await send_weaviate_request()
                tasks.append(asyncio.create_task(delayed_task(i * interval)))
            elapsed_times = await asyncio.gather(*tasks)
            total_time = sum(elapsed_times)
            wall_end = time.time()
            wall_time = wall_end - wall_start
            return elapsed_times, total_time, wall_time

        n = request.number_of_queries  # Use user-specified number of queries to send within one second
        elapsed_times, total_time, wall_time = await run_n_requests_within_one_second(n)

        # Build the output with timing intervals based on the number of queries
        result = {f"{round(i* (1.0/n), 2)}s": elapsed_times[i] for i in range(n)}
        result["total_time"] = total_time
        result["wall_time"] = wall_time
        print(result)
        return result

    finally:
        await weaviate_client.close()


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)