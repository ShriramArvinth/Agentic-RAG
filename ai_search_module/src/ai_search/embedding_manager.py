import asyncio
from pathlib import Path
from typing import Dict
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from shared_kernel.error_logger import Info, Error, Severity, log_info, log_error

class EmbeddingManager:
    """
    Singleton manager for caching HuggingFace embedding models to avoid reload overhead.
    """
    
    _instance = None
    _lock = asyncio.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if not self._initialized:
            self.model_cache: Dict[str, HuggingFaceEmbedding] = {}
            self.model_lock = asyncio.Lock()
            self._initialized = True
            log_info(Info(
                module="embedding_manager",
                message="EmbeddingManager singleton initialized"
            ))
    
    async def get_embedding_model(self, model_name: str, model_dir: str) -> HuggingFaceEmbedding:
        """
        Get cached embedding model or create if not exists.
        
        Args:
            model_name: Name of the embedding model (e.g., 'pubmedbert-base-embeddings')
            model_dir: Base directory containing models
            
        Returns:
            HuggingFaceEmbedding: Cached or newly created embedding model
        """
        cache_key = f"{model_name}:{model_dir}"
        
        # Fast path: model already cached
        if cache_key in self.model_cache:
            log_info(Info(
                module="embedding_manager",
                message=f"Cache hit for embedding model: {model_name}"
            ))
            return self.model_cache[cache_key]
        
        # Slow path: load model with lock
        async with self.model_lock:
            # Double-check pattern
            if cache_key in self.model_cache:
                return self.model_cache[cache_key]
            
            log_info(Info(
                module="embedding_manager",
                message=f"Loading embedding model: {model_name} from {model_dir}"
            ))
            
            try:
                model_path = Path(model_dir) / model_name
                embedding_model = HuggingFaceEmbedding(str(model_path))
                
                self.model_cache[cache_key] = embedding_model
                
                log_info(Info(
                    module="embedding_manager",
                    message=f"Cached embedding model: {model_name}. Cache size: {len(self.model_cache)}"
                ))
                
                return embedding_model
                
            except Exception as e:
                log_error(Error(
                    module="embedding_manager",
                    code=103,
                    description=f"Failed to load embedding model {model_name}: {str(e)}",
                    exception=e
                ), Severity.ERROR)
                raise
    
    def get_cache_info(self) -> Dict[str, any]:
        """Get information about cached models for monitoring."""
        return {
            "cached_models_count": len(self.model_cache),
            "cached_models": list(self.model_cache.keys())
        }
    
    async def clear_cache(self):
        """Clear all cached models (for testing or memory management)."""
        async with self.model_lock:
            self.model_cache.clear()
            log_info(Info(
                module="embedding_manager",
                message="Embedding model cache cleared"
            ))
    
    async def warm_cache(self, models_to_warm: list[tuple[str, str]]):
        """
        Pre-warm the cache with commonly used models during startup.
        
        Args:
            models_to_warm: List of (model_name, model_dir) tuples to pre-load
        """
        log_info(Info(
            module="embedding_manager",
            message=f"Warming embedding cache with {len(models_to_warm)} models"
        ))
        
        for model_name, model_dir in models_to_warm:
            try:
                await self.get_embedding_model(model_name, model_dir)
            except Exception as e:
                log_error(Error(
                    module="embedding_manager",
                    code=104,
                    description=f"Failed to warm cache for model {model_name}: {str(e)}",
                    exception=e
                ), Severity.WARNING)
        
        log_info(Info(
            module="embedding_manager",
            message=f"Cache warming completed. {len(self.model_cache)} models cached."
        ))

# Global singleton instance
embedding_manager = EmbeddingManager()
