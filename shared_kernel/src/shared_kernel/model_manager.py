import asyncio
from pathlib import Path
from typing import Dict
from sentence_transformers import CrossEncoder
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from .error_logger import Info, Error, Severity, log_info, log_error, create_default_trace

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
            trace = create_default_trace()
            log_info(trace, Info(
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
            trace = create_default_trace()
            log_info(trace, Info(
                module="embedding_manager",
                message=f"Cache hit for embedding model: {model_name}"
            ))
            return self.model_cache[cache_key]
        
        # Slow path: load model with lock
        async with self.model_lock:
            # Double-check pattern
            if cache_key in self.model_cache:
                return self.model_cache[cache_key]
            
            trace = create_default_trace()
            log_info(trace, Info(
                module="embedding_manager",
                message=f"Loading embedding model: {model_name} from {model_dir}"
            ))
            
            try:
                model_path = Path(model_dir) / model_name
                embedding_model = HuggingFaceEmbedding(str(model_path))
                
                self.model_cache[cache_key] = embedding_model
                
                log_info(trace, Info(
                    module="embedding_manager",
                    message=f"Cached embedding model: {model_name}. Cache size: {len(self.model_cache)}"
                ))
                
                return embedding_model
                
            except Exception as e:
                log_error(trace, Error(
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
            trace = create_default_trace()
            log_info(trace, Info(
                module="embedding_manager",
                message="Embedding model cache cleared"
            ))
    
    async def warm_cache(self, models_to_warm: list[tuple[str, str]]):
        """
        Pre-warm the cache with commonly used models during startup.
        
        Args:
            models_to_warm: List of (model_name, model_dir) tuples to pre-load
        """
        trace = create_default_trace()
        log_info(trace, Info(
            module="embedding_manager",
            message=f"Warming embedding cache with {len(models_to_warm)} models"
        ))
        
        for model_name, model_dir in models_to_warm:
            try:
                await self.get_embedding_model(model_name, model_dir)
            except Exception as e:
                log_error(trace, Error(
                    module="embedding_manager",
                    code=104,
                    description=f"Failed to warm cache for model {model_name}: {str(e)}",
                    exception=e
                ), Severity.WARNING)
        
        log_info(trace, Info(
            module="embedding_manager",
            message=f"Cache warming completed. {len(self.model_cache)} models cached."
        ))

class EncoderManager:
    """
    Singleton manager for caching CrossEncoder models to avoid reload overhead.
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
            self.model_cache: Dict[str, CrossEncoder] = {}
            self.model_lock = asyncio.Lock()
            self._initialized = True
            trace = create_default_trace()
            log_info(trace, Info(
                module="encoder_manager",
                message="EncoderManager singleton initialized"
            ))

    async def get_encoder_model(self, model_name: str, model_dir: str) -> CrossEncoder:
        """
        Get cached cross-encoder model or create if not exists.
        Args:
            model_name: Name of the cross-encoder model (e.g., 'cross-encoder-ms-marco-MiniLM-L-6-v2')
            model_dir: Base directory containing models
        Returns:
            CrossEncoder: Cached or newly created cross-encoder model
        """
        cache_key = f"{model_name}:{model_dir}"
        if cache_key in self.model_cache:
            trace = create_default_trace()
            log_info(trace, Info(
                module="encoder_manager",
                message=f"Cache hit for encoder model: {model_name}"
            ))
            return self.model_cache[cache_key]
        async with self.model_lock:
            if cache_key in self.model_cache:
                return self.model_cache[cache_key]
            trace = create_default_trace()
            log_info(trace, Info(
                module="encoder_manager",
                message=f"Loading encoder model: {model_name} from {model_dir}"
            ))
            try:
                model_path = Path(model_dir) / model_name
                encoder_model = CrossEncoder(str(model_path))
                self.model_cache[cache_key] = encoder_model
                log_info(trace, Info(
                    module="encoder_manager",
                    message=f"Cached encoder model: {model_name}. Cache size: {len(self.model_cache)}"
                ))
                return encoder_model
            except Exception as e:
                log_error(trace, Error(
                    module="encoder_manager",
                    code=203,
                    description=f"Failed to load encoder model {model_name}: {str(e)}",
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
            trace = create_default_trace()
            log_info(trace, Info(
                module="encoder_manager",
                message="Encoder model cache cleared"
            ))

    async def warm_cache(self, models_to_warm: list[tuple[str, str]]):
        """
        Pre-warm the cache with commonly used models during startup.
        Args:
            models_to_warm: List of (model_name, model_dir) tuples to pre-load
        """
        trace = create_default_trace()
        log_info(trace, Info(
            module="encoder_manager",
            message=f"Warming encoder cache with {len(models_to_warm)} models"
        ))
        for model_name, model_dir in models_to_warm:
            try:
                await self.get_encoder_model(model_name, model_dir)
            except Exception as e:
                log_error(trace, Error(
                    module="encoder_manager",
                    code=204,
                    description=f"Failed to warm cache for model {model_name}: {str(e)}",
                    exception=e
                ), Severity.WARNING)
        log_info(trace, Info(
            module="encoder_manager",
            message=f"Cache warming completed. {len(self.model_cache)} models cached."
        ))

# Global singleton instance
encoder_manager = EncoderManager()
embedding_manager = EmbeddingManager()
