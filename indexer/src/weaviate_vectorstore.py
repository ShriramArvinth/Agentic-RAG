import weaviate
from weaviate.client import WeaviateClient
from weaviate.classes.config import Property, DataType
import weaviate.classes as wvc
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from typing import List, Dict
import json
import uuid

from error_logger import (
    Error,
    Severity,
    log_error
)


def create_weaviate_client(host, port , grpc_port):
   
    client: WeaviateClient = weaviate.connect_to_local(
        host=host,
        port=port,
        grpc_port=grpc_port,
        additional_config=weaviate.config.AdditionalConfig(timeout=(30, 120))
    )
    return client

def create_llamaindex_weaviate_collection(client: WeaviateClient, collection_name: str):
    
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
            description=f"Medical data collection: {collection_name}",
            vectorizer_config=wvc.config.Configure.Vectorizer.none(),
            properties=NODE_SCHEMA,
        )
        print(f" Created collection: {collection_name}")

    except Exception as e:
        if "already exists" in str(e).lower():
            print(f" Collection {collection_name} already exists")
        else:
            log_error(
                Error(
                    module="weaviate_vectorstore",
                    code=100,
                    description=f"Failed to create collection '{collection_name}': {str(e)}",
                    exception=e
                ),
                Severity.ERROR
            )
            raise e

def upload_data_to_weaviate(client: WeaviateClient, nodes_data: List[Dict], collection_name: str):
   
    
    print(f"Processing {len(nodes_data)} nodes...")
    
    
   
    
   
    collection = client.collections.get(collection_name)
    
    
    valid_objects = []
    texts = []
    
    for i, node_dict in enumerate(nodes_data):
        if 'text' not in node_dict or not node_dict['text'].strip():
            continue
            
        node_id = node_dict.get('id', f'node-{i}')
        text_content = node_dict['text']
        metadata = node_dict.get('metadata', {})
        
        obj = {
            "text": text_content,
            "node_id": node_id,
            "title": metadata.get('title', ''),
            "keywords": metadata.get('keywords', ''),
            "summary": metadata.get('summary', ''),
            "questions": metadata.get('questions', ''),
            "symptom": metadata.get('symptom', ''),
            "disease": metadata.get('disease', ''),
            "drug": metadata.get('drug', ''), 
            "word_count": metadata.get('word_count', 0),
            "metadata": json.dumps(metadata)
        }
        
        valid_objects.append(obj)
        texts.append(text_content)
    
    if not valid_objects:
        log_error(
            Error(
                module="weaviate_vectorstore",
                code=101,
                description="No valid objects to upload",
                exception=ValueError("No valid objects to upload")
            ),
            Severity.ERROR
        )
        raise ValueError("No valid objects to upload")
    
    
    
    
    uploaded_uuids = []
    
    print(f"Uploading {len(valid_objects)} objects...")
    for obj in valid_objects:
        try:
           
            object_uuid = str(uuid.uuid4())
            
           
            result_uuid = collection.data.insert(
                properties=obj,
               
                uuid=object_uuid
            )
            
            uploaded_uuids.append(str(result_uuid))
            
        except Exception as e:
            print(f"Error inserting object: {e}")
            log_error(
                Error(
                    module="weaviate_vectorstore",
                    code=102,
                    description=f"Failed to insert object with ID {obj.get('node_id', 'unknown')}: {str(e)}",
                    exception=e
                ),
                Severity.ERROR
            )
            continue
    
    print(f" Successfully uploaded {len(uploaded_uuids)} nodes")
    return uploaded_uuids



