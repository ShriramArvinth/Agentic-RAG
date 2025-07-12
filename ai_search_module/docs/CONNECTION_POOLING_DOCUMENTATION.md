# Weaviate Connection Pooling Documentation

## Overview

This document explains the end-to-end implementation of Weaviate connection pooling in the iCliniq Intelli-RAG system. The connection pooling system is designed to handle high-concurrency scenarios efficiently by sharing database connections across multiple requests while preventing connection exhaustion.

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Core Components](#core-components)
3. [Connection Pool Lifecycle](#connection-pool-lifecycle)
4. [Request Flow](#request-flow)
5. [Configuration](#configuration)
6. [Monitoring and Statistics](#monitoring-and-statistics)
7. [Error Handling](#error-handling)
8. [Performance Characteristics](#performance-characteristics)
9. [Code References](#code-references)

## Architecture Overview

The connection pooling system consists of four main layers:

```
FastAPI Application (serve_graph.py)
        ↓
Singleton Manager (singleton.py)
        ↓
Connection Pool (retriever_logic.py)
        ↓
Weaviate Database
```

### Key Design Principles

1. **Shared Connection Pool**: One pool shared across all requests in a worker process
2. **Concurrent Connection Usage**: Each connection can handle multiple simultaneous requests
3. **Round-Robin Distribution**: Load balancing across available connections
4. **Automatic Resource Management**: Context managers ensure proper cleanup
5. **Graceful Degradation**: Overflow handling for high-demand scenarios

## Core Components

### 1. WeaviateConnectionPool

**Location**: `ai_search_module/src/ai_search/retriever_logic.py` (Lines 47-154)

The core connection pool that manages multiple Weaviate client connections.

```python
class WeaviateConnectionPool:
    def __init__(self, pool_size: int = 5, max_concurrent_per_connection: int = 10):
        self.pool_size = pool_size  # Number of connections
        self.max_concurrent_per_connection = max_concurrent_per_connection  # Requests per connection
        self.connections: List[dict] = []  # Connection metadata
        self.round_robin_index = 0  # Load balancing index
```

**Key Features**:
- **Semaphore-based Concurrency**: Each connection has a semaphore limiting concurrent requests
- **Round-Robin Selection**: Distributes requests evenly across connections
- **Connection Health Monitoring**: Automatic reconnection for dropped connections
- **Statistics Tracking**: Real-time metrics for monitoring

### 2. PooledVectorIndexRetriever

**Location**: `ai_search_module/src/ai_search/retriever_logic.py` (Lines 23-45)

A wrapper class that provides proper resource management for retrievers.

```python
class PooledVectorIndexRetriever:
    def __init__(self, retriever: VectorIndexRetriever, connection_data: dict, connection_pool):
        self.retriever = retriever
        self._pooled_connection_data = connection_data  # Connection metadata
        self._connection_pool = connection_pool  # Reference to pool
```

**Key Features**:
- **Context Manager Support**: Automatic connection return via `async with`
- **Attribute Delegation**: Transparent proxy to underlying retriever
- **Resource Cleanup**: Guaranteed connection return on completion or error

### 3. WeaviateRetriever

**Location**: `ai_search_module/src/ai_search/retriever_logic.py` (Lines 175-229)

High-level interface that manages the connection pool lifecycle.

```python
class WeaviateRetriever:
    def __init__(self, pool_size: int = 5, max_concurrent_per_connection: int = 10):
        self.connection_pool = WeaviateConnectionPool(pool_size, max_concurrent_per_connection)
```

### 4. Singleton Manager

**Location**: `ai_search_module/src/ai_search/singleton.py`

Ensures one connection pool per worker process.

```python
async def get_singleton_retriever() -> WeaviateRetriever:
    global _singleton_instance
    async with _singleton_lock:
        if _singleton_instance is None:
            pool_size = int(os.getenv("WEAVIATE_POOL_SIZE", "5"))
            max_concurrent = int(os.getenv("WEAVIATE_MAX_CONCURRENT_PER_CONNECTION", "10"))
            _singleton_instance = WeaviateRetriever(pool_size=pool_size, max_concurrent_per_connection=max_concurrent)
```

## Connection Pool Lifecycle

### 1. Initialization (Server Startup)

**Location**: `orchestrator/src/serve_graph.py` (Lines 17-23)

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    global compiled_graph
    compiled_graph = init_graph()
    # Initialize connection pool during startup
    ai_search_retriever = await get_singleton_retriever()
    yield
    # Close connection pool on shutdown
    ai_search_retriever = await get_singleton_retriever()
    await ai_search_retriever.close_pool()
```

**Process**:
1. FastAPI lifespan creates singleton retriever
2. `WeaviateConnectionPool.initialize_pool()` creates N connections
3. Each connection gets a semaphore with max concurrent limit
4. All connections are health-checked and marked as available

### 2. Pool Initialization Details

**Location**: `ai_search_module/src/ai_search/retriever_logic.py` (Lines 70-89)

```python
async def initialize_pool(self):
    for i in range(self.pool_size):
        client = self.create_weaviate_client()
        await client.connect()
        
        connection_info = {
            'client': client,
            'semaphore': asyncio.Semaphore(self.max_concurrent_per_connection),
            'active_requests': 0,
            'total_requests': 0,
            'connection_id': i
        }
        self.connections.append(connection_info)
```

### 3. Shutdown (Server Shutdown)

**Process**:
1. FastAPI lifespan calls `close_pool()`
2. All active connections are closed
3. Connection metadata is cleared
4. Resources are released

## Request Flow

### End-to-End Request Processing

```
HTTP Request → FastAPI Endpoint → LangGraph → call_retriever() → retrieve_chunks() → Connection Pool
```

### 1. Request Entry Point

**Location**: `orchestrator/src/query_enrichment_hyde_rag/common_retriever.py` (Lines 35-60)

```python
async def call_retriever(private_input: ContextGetterInput):
    ai_search_instance: AiSearch = AiSearch(model_dir=str(Path(__file__).parent.parent.parent / 'models'))
    request_obj = QueryRequest(queries=[QueryItem(query=input_query, bias=bias)], productSpecialtyKey=product_specialty_key)
    results = await ai_search_instance.retrieve_chunks(request_obj)
```

### 2. Connection Acquisition

**Location**: `ai_search_module/src/ai_search/retrieve.py` (Lines 61-72)

```python
# Get retriever using singleton pool
weaviate_retriever = await get_singleton_retriever()

# Use context manager for automatic connection cleanup
async with await weaviate_retriever.get_retriever(
    top_k=int(top_k),
    embedding_model=embedding_model,
    collection_name=collection_name,
    model_dir=self.model_dir
) as retriever:
    results_data = await multi_stage_retrieve(request.queries, retriever)
```

### 3. Connection Pool Selection Algorithm

**Location**: `ai_search_module/src/ai_search/retriever_logic.py` (Lines 91-125)

```python
async def get_connection(self):
    # Round-robin selection
    async with self._lock:
        self.total_requests += 1
        selected_index = self.round_robin_index % len(self.connections)
        self.round_robin_index += 1
        
    connection_info = self.connections[selected_index]
    
    # Acquire semaphore (blocks if connection is at capacity)
    await connection_info['semaphore'].acquire()
    
    # Health check and reconnection
    client = connection_info['client']
    if not client.is_connected():
        await client.connect()
```

### 4. Request Execution

The actual Weaviate query is executed using the acquired connection:

```python
# Location: ai_search_module/src/ai_search/retriever_logic.py (Lines 350-365)
async def handle_item(qi) -> tuple[str, List[dict]]:
    ret_results: List[NodeWithScore] = await retriever.aretrieve(qi.query)
    # Process and return results
```

### 5. Connection Return

**Location**: `ai_search_module/src/ai_search/retriever_logic.py` (Lines 41-44)

```python
async def __aexit__(self, exc_type, exc_val, exc_tb):
    """Context manager exit - automatically return connection to pool."""
    if self._connection_pool and self._pooled_connection_data:
        await self._connection_pool.return_connection(self._pooled_connection_data)
```

**Process**:
1. Context manager automatically triggers connection return
2. Semaphore is released, making slot available
3. Statistics are updated
4. Connection remains in pool for reuse

## Configuration

### Environment Variables

**Location**: `.env.example`

```bash
# Weaviate Database Configuration
WEAVIATE_HOST=localhost
WEAVIATE_PORT=8080
WEAVIATE_GRPC_PORT=50051

# Connection Pool Configuration
WEAVIATE_POOL_SIZE=5                          # Number of connections in pool
WEAVIATE_MAX_CONCURRENT_PER_CONNECTION=10     # Max concurrent requests per connection
```

### Default Configuration

```python
# Default pool capacity: 5 connections × 10 concurrent = 50 total concurrent requests
pool_size = int(os.getenv("WEAVIATE_POOL_SIZE", "5"))
max_concurrent = int(os.getenv("WEAVIATE_MAX_CONCURRENT_PER_CONNECTION", "10"))
```

### Capacity Planning

| Pool Size | Concurrent/Connection | Total Capacity | Use Case |
|-----------|----------------------|----------------|----------|
| 3 | 5 | 15 | Development |
| 5 | 10 | 50 | Production (default) |
| 10 | 15 | 150 | High-load production |
| 15 | 20 | 300 | Enterprise scale |

## Monitoring and Statistics

### Real-time Pool Statistics

**Location**: `ai_search_module/src/ai_search/retriever_logic.py` (Lines 155-174)

```python
def get_pool_stats(self) -> dict:
    return {
        "pool_size": self.pool_size,
        "max_concurrent_per_connection": self.max_concurrent_per_connection,
        "max_total_concurrent": self.pool_size * self.max_concurrent_per_connection,
        "total_active_requests": total_active,
        "total_requests_handled": total_handled,
        "total_available_slots": (self.pool_size * self.max_concurrent_per_connection) - total_active,
        "connection_details": connection_stats
    }
```

### Example Statistics Output

```json
{
  "pool_size": 5,
  "max_concurrent_per_connection": 10,
  "max_total_concurrent": 50,
  "total_active_requests": 12,
  "total_requests_handled": 1567,
  "total_available_slots": 38,
  "connection_details": [
    {
      "connection_id": 0,
      "active_requests": 3,
      "total_requests": 342,
      "available_slots": 7
    },
    {
      "connection_id": 1,
      "active_requests": 2,
      "total_requests": 298,
      "available_slots": 8
    }
  ]
}
```

### Logging

**Connection Acquisition**:
```
Using connection 2, active requests: 7/10
```

**Connection Return**:
```
Released connection 2, active requests: 6/10
```

**Pool Initialization**:
```
Weaviate connection pool initialized with 5 connections, 10 concurrent requests per connection
```

## Error Handling

### Connection Failures

1. **Connection Drop Detection**:
   ```python
   if not client.is_connected():
       await client.connect()
   ```

2. **Retriever Creation Failure**:
   ```python
   except Exception as e:
       await self.connection_pool.return_connection(connection_data)
       log_error(Error(...))
       raise
   ```

3. **Pool Exhaustion**:
   - Requests wait for available slots (backpressure)
   - No hard failures, automatic queuing

### Graceful Degradation

- **Semaphore Blocking**: Requests wait for available connection slots
- **Automatic Reconnection**: Dropped connections are reconnected on next use
- **Resource Cleanup**: Context managers ensure connections are always returned

## Performance Characteristics

### Throughput

- **Theoretical Maximum**: `pool_size × max_concurrent_per_connection`
- **Default Configuration**: 50 concurrent requests
- **Actual Performance**: Depends on query complexity and Weaviate response time

### Latency

- **Connection Acquisition**: ~1-5ms (in-memory semaphore)
- **Connection Reuse**: No connection establishment overhead
- **Round-robin Overhead**: Negligible (~0.1ms)

### Memory Usage

- **Per Connection**: ~50-100MB (Weaviate client + buffers)
- **Default Pool**: ~250-500MB total
- **Scaling**: Linear with pool size

### Scalability Limits

| Component | Limit | Bottleneck |
|-----------|--------|------------|
| Pool Size | ~50 connections | Weaviate server capacity |
| Concurrent/Connection | ~20-30 | Network/CPU resources |
| Total Requests | ~1000-1500 | System memory + Weaviate limits |

## Code References

### Key Files and Their Roles

1. **`retriever_logic.py`** (Lines 23-402)
   - Core connection pooling implementation
   - Connection management and statistics
   - Request routing and load balancing

2. **`singleton.py`** (Lines 1-20)
   - Singleton pattern for pool sharing
   - Environment variable configuration
   - Thread-safe initialization

3. **`retrieve.py`** (Lines 61-75)
   - High-level retrieval interface
   - Context manager usage
   - Error handling and logging

4. **`serve_graph.py`** (Lines 17-26)
   - Application lifecycle management
   - Pool initialization and cleanup
   - FastAPI integration

5. **`common_retriever.py`** (Lines 45-55)
   - Request entry point
   - Query construction and execution
   - Result processing

### Critical Code Paths

1. **Pool Initialization**:
   ```
   serve_graph.py:19 → singleton.py:11 → retriever_logic.py:177 → retriever_logic.py:70
   ```

2. **Request Processing**:
   ```
   common_retriever.py:50 → retrieve.py:65 → retriever_logic.py:190 → retriever_logic.py:91
   ```

3. **Connection Return**:
   ```
   retrieve.py:72 → retriever_logic.py:43 → retriever_logic.py:127
   ```

## Best Practices

### Development

1. **Use Context Managers**: Always use `async with` for automatic resource cleanup
2. **Monitor Pool Stats**: Regularly check pool utilization in production
3. **Tune Configuration**: Adjust pool size based on actual load patterns
4. **Error Handling**: Implement proper error recovery for connection failures

### Production Deployment

1. **Environment Variables**: Configure pool size based on expected load
2. **Health Checks**: Monitor connection pool health via statistics endpoint
3. **Alerting**: Set up alerts for pool exhaustion or connection failures
4. **Load Testing**: Validate pool performance under expected traffic

### Performance Optimization

1. **Pool Sizing**: Start with default (5×10=50), adjust based on metrics
2. **Connection Reuse**: Ensure context managers are used correctly
3. **Query Optimization**: Optimize Weaviate queries to reduce connection hold time
4. **Monitoring**: Use pool statistics to identify bottlenecks

## Troubleshooting

### Common Issues

1. **Pool Exhaustion**: Increase `WEAVIATE_POOL_SIZE` or `WEAVIATE_MAX_CONCURRENT_PER_CONNECTION`
2. **Slow Responses**: Check Weaviate server performance and query complexity
3. **Memory Issues**: Reduce pool size or optimize query patterns
4. **Connection Drops**: Implement connection retry logic and monitor network stability

### Debugging Tools

1. **Pool Statistics**: Use `get_pool_stats()` for real-time metrics
2. **Logging**: Enable debug logging for connection lifecycle events
3. **Metrics**: Monitor request latency and error rates
4. **Profiling**: Use async profilers to identify bottlenecks

---

*This documentation covers the complete connection pooling implementation as of July 2025. For the latest updates, refer to the source code in the referenced files.*
