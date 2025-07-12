# Connection Pooling Quick Reference

## TL;DR

The Weaviate connection pooling system allows **50 concurrent requests** by default (5 connections × 10 concurrent each). It automatically manages connections, prevents resource exhaustion, and provides high throughput for vector database operations.

## Key Numbers (Default Configuration)

```
Pool Size: 5 connections
Concurrent per Connection: 10 requests  
Total Capacity: 50 concurrent requests
Memory Usage: ~300MB
Response Time: 50-200ms (typical)
```

## Environment Variables

```bash
# Required
WEAVIATE_HOST=localhost
WEAVIATE_PORT=8080
WEAVIATE_GRPC_PORT=50051

# Optional (with defaults)
WEAVIATE_POOL_SIZE=5
WEAVIATE_MAX_CONCURRENT_PER_CONNECTION=10
```

## Usage Pattern (Recommended)

```python
# ✅ Good: Use context manager for automatic cleanup
weaviate_retriever = await get_singleton_retriever()
async with await weaviate_retriever.get_retriever(
    top_k=10,
    embedding_model="model_name",
    collection_name="collection",
    model_dir="/path/to/models"
) as retriever:
    results = await multi_stage_retrieve(queries, retriever)
    # Connection automatically returned to pool
```

## How It Works (Simple)

1. **Pool Creation**: 5 Weaviate connections created at startup
2. **Request Arrives**: Round-robin selects next available connection
3. **Semaphore Check**: If connection has free slots (max 10), proceed
4. **Query Execution**: Use shared connection for database query
5. **Cleanup**: Context manager returns connection to pool

## Monitoring

### Get Pool Statistics
```python
pool_stats = weaviate_retriever.connection_pool.get_pool_stats()
print(f"Active requests: {pool_stats['total_active_requests']}")
print(f"Available slots: {pool_stats['total_available_slots']}")
```

### Key Metrics to Watch
- `total_active_requests`: Should be < total capacity
- `total_available_slots`: Should be > 0 under normal load
- Connection-level `active_requests`: Should be balanced across connections

## Performance Tuning

### For Higher Load
```bash
# Increase total capacity to 150 concurrent requests
WEAVIATE_POOL_SIZE=10
WEAVIATE_MAX_CONCURRENT_PER_CONNECTION=15
```

### For Memory Optimization
```bash
# Reduce memory usage for lower load scenarios
WEAVIATE_POOL_SIZE=3
WEAVIATE_MAX_CONCURRENT_PER_CONNECTION=8
```

## Troubleshooting

### Slow Responses
- Check `get_pool_stats()` for pool exhaustion
- Monitor Weaviate server performance
- Consider increasing pool size

### Memory Issues
- Reduce `WEAVIATE_POOL_SIZE`
- Monitor actual concurrent request patterns

### Connection Errors
- Check Weaviate server health
- Verify network connectivity
- Review connection timeout settings

## Architecture Flow

```
HTTP Request → FastAPI → LangGraph → retrieve_chunks() → Connection Pool → Weaviate
     ↑                                                           ↓
     └─────────────── Results ←─────────── Context Manager ←─────┘
```

## File Locations

| Component | File | Key Functions |
|-----------|------|---------------|
| Connection Pool | `ai_search/retriever_logic.py` | `WeaviateConnectionPool` |
| Singleton Manager | `ai_search/singleton.py` | `get_singleton_retriever()` |
| High-level API | `ai_search/retrieve.py` | `retrieve_chunks()` |
| Lifecycle | `orchestrator/serve_graph.py` | FastAPI `lifespan()` |

## Common Code Patterns

### Getting a Retriever
```python
# Get singleton (creates pool on first call)
retriever_manager = await get_singleton_retriever()

# Get retriever with context manager
async with await retriever_manager.get_retriever(...) as retriever:
    # Use retriever
    pass
```

### Error Handling
```python
try:
    async with await weaviate_retriever.get_retriever(...) as retriever:
        results = await multi_stage_retrieve(queries, retriever)
        return results
except Exception as e:
    log_error(Error(...))
    raise
# Connection automatically returned even on error
```

### Pool Initialization (Application Startup)
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize connection pool
    ai_search_retriever = await get_singleton_retriever()
    yield
    # Cleanup connections  
    await ai_search_retriever.close_pool()
```

## Configuration Examples

### Development
```bash
WEAVIATE_POOL_SIZE=2
WEAVIATE_MAX_CONCURRENT_PER_CONNECTION=5
# Total capacity: 10 concurrent requests
```

### Production (Default)
```bash
WEAVIATE_POOL_SIZE=5
WEAVIATE_MAX_CONCURRENT_PER_CONNECTION=10
# Total capacity: 50 concurrent requests
```

### High-Load Production
```bash
WEAVIATE_POOL_SIZE=10
WEAVIATE_MAX_CONCURRENT_PER_CONNECTION=15
# Total capacity: 150 concurrent requests
```

## Migration from Single Connection

### Before (Old Code)
```python
# ❌ Old: Single connection for all requests
client = create_weaviate_client()
retriever = create_retriever(client)
results = await retriever.aretrieve(query)
```

### After (New Code)
```python
# ✅ New: Pooled connections with automatic management
weaviate_retriever = await get_singleton_retriever()
async with await weaviate_retriever.get_retriever(...) as retriever:
    results = await retriever.aretrieve(query)
```

## Best Practices Summary

1. **Always use context managers** (`async with`) for automatic cleanup
2. **Configure pool size** based on expected concurrent load  
3. **Monitor pool statistics** in production
4. **Handle errors gracefully** - connections are automatically returned
5. **Test under load** to validate configuration
6. **Use environment variables** for configuration, not hardcoded values

---

*For detailed information, see [CONNECTION_POOLING_DOCUMENTATION.md](./CONNECTION_POOLING_DOCUMENTATION.md)*
