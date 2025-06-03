import json
import pathlib
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List
from contextlib import asynccontextmanager
from llama_index.vector_stores.weaviate import WeaviateVectorStore
import weaviate
from weaviate.classes.init import AdditionalConfig, Timeout
from weaviate.client import WeaviateClient
from llama_index.core import VectorStoreIndex
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
import uvicorn
import logging
import asyncio
from llama_index.core.indices.vector_store.retrievers import (
    VectorIndexRetriever,
)
from fetch_configs import fetch_initial_config, fetch_data_files_from_gcs
import os

from error_logger import (
    Error,
    Severity,
    log_error
)

load_dotenv()

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s - %(message)s"
)

weaviate_client = None

def create_weaviate_client():
    host = os.getenv("WEAVIATE_HOST")
    port = int(os.getenv("WEAVIATE_PORT"))
    grpc_port = int(os.getenv("WEAVIATE_GRPC_PORT"))
    client = weaviate.use_async_with_local(
        host=host,
        port=port,
        grpc_port=grpc_port,
        additional_config=AdditionalConfig(
            timeout=Timeout(init=30, query=60, insert=120)
        )
    )

    logger.info(f"Connected to Weaviate instance at {host}:{port}")
    return client

@asynccontextmanager
async def lifespan(app: FastAPI):

    global weaviate_client
    weaviate_client = create_weaviate_client()
    await weaviate_client.connect()

    yield

    if weaviate_client:
        weaviate_client.close()
        logger.info("Weaviate client connection closed")
        
app = FastAPI(
    title="Document Retriever API", 
    description="API for retrieving relevant document chunks based on queries",
    lifespan=lifespan
)

class QueryRequest(BaseModel):
    queries: list[str]
    productSpecialtyKey: str

# Updated response models
class SingleQueryResult(BaseModel):
    query: str
    chunks: List[str]

class QueryResponse(BaseModel):
    results: List[SingleQueryResult]

def fetch_service_specific_configs(service_specific_configs: dict, config_names: list[str], bucket_name: str, directory_name: str = "") -> list[str]:
    results = []
    file_paths_in_bucket = []

    # first pass: separate inline vs file, preserve order
    for name in config_names:
        cfg = next((c for c in service_specific_configs if c["name"] == name), None)
        if cfg is None:
            raise ValueError(f"Config '{name}' not found in service_specific_configs")
        cfg_type = cfg.get("type")
        if cfg_type == "inline":
            results.append(cfg["value"])
        elif cfg_type == "file":
            file_paths_in_bucket.append(cfg["value"])
            results.append(None)
        else:
            raise ValueError(f"Unknown config type '{cfg_type}' for '{name}'")

    # fetch all file-type configs at once
    fetched_files = fetch_data_files_from_gcs(
        bucket_name=bucket_name,
        directory_name=directory_name,
        file_paths_in_bucket=file_paths_in_bucket
    )

    # second pass: fill in file results in original order
    file_idx = 0
    for i, val in enumerate(results):
        if val is None:
            results[i] = fetched_files[file_idx]
            file_idx += 1

    return results

def get_retriever(top_k: int, embedding_model: str, collection_name: str) -> VectorIndexRetriever:
    
    if weaviate_client is None:
        log_error(
                Error(
                    module="retrieve_get_retriever",
                    code=100,
                    description="Weaviate client not initialized",
                    excpetion=Exception("Weaviate client not initialized")
                ),
                Severity.ERROR
            )
        raise HTTPException(status_code=500, detail="Weaviate client not initialized")
    
    try:
        vector_store = WeaviateVectorStore(weaviate_client=weaviate_client, index_name=collection_name)
        retriever: VectorIndexRetriever = VectorStoreIndex.from_vector_store(
            vector_store,
            embed_model=HuggingFaceEmbedding(f'../models/{embedding_model}/')
        ).as_retriever()
        retriever.similarity_top_k = top_k
        return retriever
    except Exception as e:
        log_error(
            Error(
                module="retrieve_error_creating_retriever",
                code=101,
                description=f"Error creating retriever: {str(e)}",
                excpetion=e
            ),
            Severity.ERROR
        )
        raise HTTPException(status_code=500, detail=f"Error creating retriever: {str(e)}")

@app.post("/retrieve", response_model=QueryResponse)
async def retrieve_chunks(request: QueryRequest):
    try:
        key_parts = request.productSpecialtyKey.split('/', 1)
        if len(key_parts) < 2:
            raise ValueError(f"Invalid productSpecialtyKey format: '{request.productSpecialtyKey}'. Expected 'bucket_name/directory_name'.")
        bucket_name, directory_name = key_parts
        config_content_str = fetch_initial_config(bucket_name, directory_name)
        parsed_configs = json.loads(config_content_str)
        retriever_group= next(
            (group for group in parsed_configs["group"] if group["name"] == "retriever"),
            None
        )

        collection_name, embedding_model, top_k = fetch_service_specific_configs(
            service_specific_configs=retriever_group["configs"],
            bucket_name=bucket_name,
            directory_name=directory_name,
            config_names=["Vector Store", "embedding model", "top k"]
        )

        retriever = get_retriever(
            top_k=int(top_k),
            embedding_model=embedding_model,
            collection_name=collection_name
        )

        # Helper async function to retrieve chunks for a single query
        async def _get_chunks_for_query(query_str: str, retriever_instance: VectorIndexRetriever) -> SingleQueryResult:
            nodes = await retriever_instance.aretrieve(query_str)  # Use aretrieve for async
            chunks = [node.get_content() for node in nodes]
            return SingleQueryResult(query=query_str, chunks=chunks)

        # Create a list of tasks for concurrent execution
        tasks = [_get_chunks_for_query(q, retriever) for q in request.queries]
        
        # Run all tasks concurrently
        query_results: List[SingleQueryResult] = await asyncio.gather(*tasks)
        
        return QueryResponse(results=query_results)
    
    except Exception as e:
        log_error(
            Error(
                module="retrieve_error_retrieving_chunks",
                code=102,
                description=f"Retrieval error: {str(e)}",
                excpetion=e
            ),
            Severity.ERROR
        )
        raise HTTPException(status_code=500, detail=f"Retrieval error: {str(e)}")

if __name__ == "__main__":
    uvicorn.run("retrieve:app", host="0.0.0.0", port=8080, reload=True)