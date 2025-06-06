import json
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List
from contextlib import asynccontextmanager
import uvicorn
import asyncio
from fetch_configs import fetch_initial_config
from retriever_logic import (
    WeaviateRetriever,
    fetch_service_specific_configs,
    retrieve_chunks_for_query
)
from error_logger import (
    Error,
    Info,
    Severity,
    log_error,
    log_info
)

load_dotenv()

# Global retriever instance
weaviate_retriever = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global weaviate_retriever
    weaviate_retriever = WeaviateRetriever()
    await weaviate_retriever.initialize_client()
    
    yield
    
    if weaviate_retriever:
        weaviate_retriever.close_client()
        
app = FastAPI(
    title="Document Retriever API", 
    description="API for retrieving relevant document chunks based on queries with support for different query types (standard, semantic, keyword, hybrid, enhanced)",
    lifespan=lifespan
)

class QueryItem(BaseModel):
    query: str
    type: str

class QueryRequest(BaseModel):
    queries: list[QueryItem]
    productSpecialtyKey: str

# Updated response models
class SingleQueryResult(BaseModel):
    query: str
    type: str
    chunks: List[str]

class QueryResponse(BaseModel):
    results: List[SingleQueryResult]

@app.post("/retrieve", response_model=QueryResponse)
async def retrieve_chunks(request: QueryRequest):
    try:
        key_parts = request.productSpecialtyKey.split('/', 1)
        if len(key_parts) < 2:
            raise ValueError(f"Invalid productSpecialtyKey format: '{request.productSpecialtyKey}'. Expected 'bucket_name/directory_name'.")
        bucket_name, directory_name = key_parts
        config_content_str = fetch_initial_config(bucket_name, directory_name)
        parsed_configs = json.loads(config_content_str)
        retriever_group = next(
            (group for group in parsed_configs["group"] if group["name"] == "retriever"),
            None
        )

        collection_name, embedding_model, top_k, chunk_token_bias_str = fetch_service_specific_configs(
            service_specific_configs=retriever_group["configs"],
            bucket_name=bucket_name,
            directory_name=directory_name,
            config_names=["Vector Store", "embedding model", "top k", "chunk token bias"]
        )

        # Parse chunk token bias JSON
        chunk_token_bias = json.loads(chunk_token_bias_str)

        retriever = weaviate_retriever.get_retriever(
            top_k=int(top_k),
            embedding_model=embedding_model,
            collection_name=collection_name
        )

        # Create a list of tasks for concurrent execution
        tasks = [
            retrieve_chunks_for_query(q.query, q.type, retriever, chunk_token_bias) 
            for q in request.queries
        ]
        
        # Run all tasks concurrently
        query_results_data = await asyncio.gather(*tasks)
        
        # Convert to response format
        query_results = [
            SingleQueryResult(query=query, type=query_type, chunks=chunks)
            for query, query_type, chunks in query_results_data
        ]
        
        log_info(Info(
            module="retrieve_api",
            message=f"Successfully processed {len(request.queries)} queries for product specialty: {request.productSpecialtyKey}"
        ))
        
        return QueryResponse(results=query_results)
    
    except Exception as e:
        log_error(
            Error(
                module="retrieve_error_retrieving_chunks",
                code=102,
                description=f"Retrieval error: {str(e)}",
                exception=e
            ),
            Severity.ERROR
        )
        raise HTTPException(status_code=500, detail=f"Retrieval error: {str(e)}")

if __name__ == "__main__":
    uvicorn.run("retrieve:app", host="0.0.0.0", port=8080, reload=True)