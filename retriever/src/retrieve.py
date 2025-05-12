import json
import pathlib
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
import sys
from llama_index.core.indices.vector_store.retrievers import (
    VectorIndexRetriever,
)

from error_logger import (
    Error,
    Severity,
    log_error
)

weaviate_client = None

def create_weaviate_client():
    config = json.loads(
        pathlib.Path(__file__).parent.parent.joinpath("configs/config_1.json").read_text()
    )

    client: WeaviateClient = weaviate.connect_to_local(
        host=config["instance_config"]["host"],
        port=config["instance_config"]["port"],
        grpc_port=config["instance_config"]["grpc_port"],
        additional_config=AdditionalConfig(
            timeout=Timeout(init=30, query=60, insert=120)
        )
    )

    log_error(
        Error(
            module="retrieve_weaviate_client_connection",
            code=100,
            description=f"Connected to Weaviate instance at {config['instance_config']['host']}:{config['instance_config']['port']}",
            excpetion=Exception("No exception")
        ),
        Severity.INFO
    )

    return client

@asynccontextmanager
async def lifespan(app: FastAPI):

    global weaviate_client
    weaviate_client = create_weaviate_client()

    yield

    if weaviate_client:
        weaviate_client.close()

        log_error(
            Error(
                module="retrieve_lifespan",
                code=101,
                description="Closed Weaviate client connection",
                excpetion=Exception("No exception")
            ),
            Severity.INFO
        )

app = FastAPI(
    title="Document Retriever API", 
    description="API for retrieving relevant document chunks based on queries",
    lifespan=lifespan
)

class QueryRequest(BaseModel):
    collection_name: str
    embedding_model: str = "pubmedbert-base-embeddings"
    query: str
    top_k: int = 5

class QueryResponse(BaseModel):
    chunks: List[str]
    query: str

def get_retriever(top_k, embedding_model) -> VectorIndexRetriever:
    
    if weaviate_client is None:
        log_error(
                Error(
                    module="retrieve_get_retriever",
                    code=102,
                    description="Weaviate client not initialized",
                    excpetion=Exception("Weaviate client not initialized")
                ),
                Severity.ERROR
            )
        raise HTTPException(status_code=500, detail="Weaviate client not initialized")
    
    try:
        vector_store = WeaviateVectorStore(weaviate_client=weaviate_client, index_name="Weight_loss_drugs_test")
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
                code=103,
                description=f"Error creating retriever: {str(e)}",
                excpetion=e
            ),
            Severity.ERROR
        )
        raise HTTPException(status_code=500, detail=f"Error creating retriever: {str(e)}")

@app.post("/retrieve", response_model=QueryResponse)
async def retrieve_chunks(request: QueryRequest):
    try:
        retriever = get_retriever(top_k=request.top_k, embedding_model=request.embedding_model)
        nodes = retriever.retrieve(request.query)
        
        # Extract just the text content from each node
        chunks = [node.get_content() for node in nodes]
        
        return QueryResponse(chunks=chunks, query=request.query)
    
    except Exception as e:
        log_error(
            Error(
                module="retrieve_error_retrieving_chunks",
                code=104,
                description=f"Retrieval error: {str(e)}",
                excpetion=e
            ),
            Severity.ERROR
        )
        raise HTTPException(status_code=500, detail=f"Retrieval error: {str(e)}")

if __name__ == "__main__":
    uvicorn.run("retrieve:app", host="0.0.0.0", port=8080, reload=True)