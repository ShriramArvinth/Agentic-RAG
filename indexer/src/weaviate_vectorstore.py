import weaviate
from weaviate.client import WeaviateClient
from weaviate.classes.config import Property, DataType
from weaviate.classes.config import Configure
import weaviate.classes as wvc
from llama_index.vector_stores.weaviate import WeaviateVectorStore
from llama_index.core.schema import BaseNode
from typing import List, Dict

# Function to create a Weaviate client
def create_weaviate_client(host, port, grpc_port):
    """
    This function creates a Weaviate client instance.
    """
    client: WeaviateClient = weaviate.connect_to_local(
        host=host,
        port=port,
        grpc_port=grpc_port
    )
    return client

def create_llamaindex_weaviate_collection(client: WeaviateClient, collection_name: str):
    """
    Creates a collection optimized for LlamaIndex in Weaviate.
    """
    # Llamaindex uses the Python Client v3 of Weaviate, which use classes instead of collections. We use the v4 client
    NODE_SCHEMA: List[Property] = [
        Property(
            name="text",
            data_type=DataType.TEXT,
            description="Text property"
        ),
        Property(
            name="ref_doc_id",
            data_type=DataType.TEXT,
            description="The ref_doc_id of the Node"
        ),
        Property(
            name="node_info",
            data_type=DataType.TEXT,
            description="node_info (in JSON)"
        ),
        Property(
            name="relationships",
            data_type=DataType.TEXT,
            description="The relationships of the node (in JSON)"
        ),
    ]

    try:
        client.collections.create(
            name=collection_name,
            description=f"collection for the {collection_name}",
            vector_config=wvc.config.Configure.Vectorizer.none(),
            properties=NODE_SCHEMA,
        )
    except Exception as e:
        print(f"An error occurred: {e}")

# Function to upload data to Weaviate
def upload_data_to_weaviate(client: WeaviateClient, nodes: List[BaseNode], index_name: str):
    """
    Uploads data to Weaviate using LlamaIndex VectorStore.
    
    Args:
        client: WeaviateClient instance
        nodes: List of BaseNode objects to be added
        index_name: Name of the collection to add nodes to
        
    Returns:
        List of IDs for the added nodes
    """
    vector_store = WeaviateVectorStore(weaviate_client=client, index_name=index_name)
    ids = vector_store.add(nodes=nodes)
    print(f"Added {len(ids)} nodes to Weaviate collection {index_name}")
    return ids