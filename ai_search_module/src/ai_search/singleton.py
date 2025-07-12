from typing import Optional
from ai_search.retriever_logic import WeaviateRetriever
import asyncio
import os
from ai_search.error_logger import Info, log_info

# Module‐level singleton holder and lock
_singleton_instance: Optional[WeaviateRetriever] = None
_singleton_lock = asyncio.Lock()

async def get_singleton_retriever() -> WeaviateRetriever:
    global _singleton_instance
    async with _singleton_lock:
        if _singleton_instance is None:
            # Get pool size and concurrency from environment or defaults
            pool_size = int(os.getenv("WEAVIATE_POOL_SIZE", "5"))
            max_concurrent = int(os.getenv("WEAVIATE_MAX_CONCURRENT_PER_CONNECTION", "10"))
            _singleton_instance = WeaviateRetriever(pool_size=pool_size, max_concurrent_per_connection=max_concurrent)
            await _singleton_instance.initialize_pool()
            log_info(Info(
                module="ai_search.singleton",
                message=f"Weaviate connection pool singleton created with {pool_size} connections, {max_concurrent} concurrent per connection"
            ))

    return _singleton_instance