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
            # Get pool size from environment or default to 5
            pool_size = int(os.getenv("WEAVIATE_POOL_SIZE", "5"))
            _singleton_instance = WeaviateRetriever(pool_size=pool_size)
            await _singleton_instance.initialize_pool()
            log_info(Info(
                module="ai_search.singleton",
                message=f"Weaviate connection pool singleton created with {pool_size} connections"
            ))

    return _singleton_instance