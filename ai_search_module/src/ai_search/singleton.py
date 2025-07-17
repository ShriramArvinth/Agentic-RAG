from typing import Optional
from ai_search.retriever_logic import WeaviateRetriever
import asyncio
from shared_kernel.error_logger import Info, log_info
from ai_search.utils import log_start, log_end

# Module‐level singleton holder and lock
_singleton_instance: Optional[WeaviateRetriever] = None
_singleton_lock = asyncio.Lock()

async def get_singleton_retriever() -> WeaviateRetriever:
    global _singleton_instance
    async with _singleton_lock:
        if _singleton_instance is None:
            _singleton_instance = WeaviateRetriever()
            await _singleton_instance.initialize_client()
        if not _singleton_instance.weaviate_client.is_connected():
            await _singleton_instance.initialize_client()
            log_start("log_info", "Calling log_info for Weaviate client reinitialization")
            log_info(Info(
                module="ai_search.singleton",
                message="Weaviate client was not connected and has been initialized again."
            ))
            log_end("log_info", "Finished log_info for Weaviate client reinitialization")

    return _singleton_instance