# AI Search Module

This module implements the retrieval component of the RAG system, providing sophisticated document search capabilities using vector embeddings and Weaviate.

## Technical Overview

### Retriever Implementation
The module uses a modular approach with the following components:

1. **Vector Store Interface**
   - Weaviate integration for vector storage and retrieval
   - Configurable schema and class definitions
   - Optimized batch operations for document storage

2. **Embedding Generation**
   - HuggingFace model integration for text embeddings
   - Batched embedding generation for efficiency
   - Customizable model selection via configuration

3. **Search Logic**
   - Hybrid search capabilities (vector + keyword)
   - Configurable search parameters (k, distance metrics)
   - Result filtering and post-processing

## Core Components

### WeaviateRetriever
The main retriever class that implements the search logic:

```python
from ai_search.retriever_logic import WeaviateRetriever

retriever = WeaviateRetriever(
    weaviate_client=client,
    index_name="Documents",
    embedding_model="sentence-transformers/all-mpnet-base-v2"
)
```

### Query Processing
Supports various query types:
- Direct vector similarity search
- Hybrid search with BM25
- Filtered searches using metadata

## Configuration
The module is configured via Google Cloud Storage, with support for:
- Vector store connection settings
- Embedding model selection
- Search parameters and thresholds
- Batch processing settings

## Integration
Designed for seamless integration with the RAG Agent module:
```python
results = await retriever.get_relevant_chunks(
    query=query,
    filters={},
    limit=5
)
```

## Requirements
- Python 3.11+
- See `pyproject.toml` for complete dependency list