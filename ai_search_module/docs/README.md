# AI Search Module - Connection Pooling Implementation

This module implements a high-performance Weaviate connection pooling system for the iCliniq Intelli-RAG application. The connection pooling system provides efficient resource management, high concurrency, and automatic scaling for vector database operations.

## 📚 Documentation

| Document | Description | Target Audience |
|----------|-------------|-----------------|
| **[CONNECTION_POOLING_DOCUMENTATION.md](./CONNECTION_POOLING_DOCUMENTATION.md)** | Complete technical documentation with code references | Developers, DevOps |
| **[ARCHITECTURE_DIAGRAMS.md](./ARCHITECTURE_DIAGRAMS.md)** | Visual diagrams and flow charts | Architects, Team Leads |
| **[QUICK_REFERENCE.md](./QUICK_REFERENCE.md)** | Quick start guide and common patterns | All Developers |

## 🚀 Quick Start

### 1. Configuration
```bash
# Environment variables (.env file)
WEAVIATE_HOST=localhost
WEAVIATE_PORT=8080
WEAVIATE_GRPC_PORT=50051
WEAVIATE_POOL_SIZE=5
WEAVIATE_MAX_CONCURRENT_PER_CONNECTION=10
```

### 2. Basic Usage
```python
from ai_search.singleton import get_singleton_retriever
from ai_search.retriever_logic import multi_stage_retrieve

# Get retriever with automatic connection management
weaviate_retriever = await get_singleton_retriever()
async with await weaviate_retriever.get_retriever(
    top_k=10,
    embedding_model="model_name", 
    collection_name="collection",
    model_dir="/path/to/models"
) as retriever:
    results = await multi_stage_retrieve(queries, retriever)
```

## 📊 Performance Characteristics

- **Default Capacity**: 50 concurrent requests (5 connections × 10 per connection)
- **Response Time**: 50-200ms typical
- **Memory Usage**: ~300MB for default configuration  
- **Throughput**: 200-500 requests/second depending on query complexity

## 🏗️ Architecture Overview

```
FastAPI App → Singleton Manager → Connection Pool → Weaviate Database
     ↑                                    ↓
     └─────── Results ←─────── Context Manager
```

**Key Components:**
- **WeaviateConnectionPool**: Core pooling logic with semaphore-based concurrency
- **PooledVectorIndexRetriever**: Context manager wrapper for automatic cleanup  
- **Singleton Manager**: Ensures one pool per worker process
- **FastAPI Lifecycle**: Handles pool initialization and shutdown

## Features
- High-performance connection pooling (50+ concurrent requests)
- Automatic resource management via context managers
- Round-robin load balancing across connections
- Real-time monitoring and statistics
- Environment-based configuration
- Singleton pattern for efficient resource usage
- Graceful shutdown and cleanup

## Installation
From the `ai_search_module` directory:
```bash
pip install .
```

## Requirements
- Python 3.11+
- Weaviate Server v1.20+
- AsyncIO support
- See `pyproject.toml` for complete dependencies