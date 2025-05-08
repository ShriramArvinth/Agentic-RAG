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
from llama_index.core.indices.vector_store.retrievers import (
    VectorIndexRetriever,
)

weaviate_client = None

def create_weaviate_client():
    client: WeaviateClient = weaviate.connect_to_local(
        host="35.202.131.76",
        port=8080,
        grpc_port=50051,
        additional_config=AdditionalConfig(
            timeout=Timeout(init=30, query=60, insert=120)  # Values in seconds
        )
    )
    return client

@asynccontextmanager
async def lifespan(app: FastAPI):

    global weaviate_client
    weaviate_client = create_weaviate_client()

    yield

    if weaviate_client:
        weaviate_client.close()

app = FastAPI(
    title="Document Retriever API", 
    description="API for retrieving relevant document chunks based on queries",
    lifespan=lifespan
)

class QueryRequest(BaseModel):
    query: str
    top_k: int = 5

class QueryResponse(BaseModel):
    chunks: List[str]
    query: str

def get_retriever(top_k: int = 5):
    if weaviate_client is None:
        raise HTTPException(status_code=500, detail="Weaviate client not initialized")
    
    try:
        vector_store = WeaviateVectorStore(weaviate_client=weaviate_client, index_name="Weight_loss_drugs_test")
        retriever: VectorIndexRetriever = VectorStoreIndex.from_vector_store(
            vector_store,
            embed_model=HuggingFaceEmbedding('/app/models/pubmedbert-base-embeddings/')
        ).as_retriever()
        retriever.similarity_top_k = top_k
        return retriever
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating retriever: {str(e)}")

@app.post("/retrieve", response_model=QueryResponse)
async def retrieve_chunks(request: QueryRequest):
    try:
        retriever = get_retriever(top_k=request.top_k)
        nodes = retriever.retrieve(request.query)
        
        # Extract just the text content from each node
        chunks = [node.get_content() for node in nodes]
        
        return QueryResponse(chunks=chunks, query=request.query)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Retrieval error: {str(e)}")

if __name__ == "__main__":
    uvicorn.run("retrieve:app", host="0.0.0.0", port=8080, reload=True)