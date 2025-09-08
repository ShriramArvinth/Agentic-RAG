"""Fitness Response Cache Implementation

This module provides intelligent caching for fitness API responses to optimize 
performance while ensuring immediate detection of service recovery.

Features:
- Success-only caching: Only caches "ok" responses from fitness APIs
- TTL-based expiration: Configurable cache duration (default 1 hour)
- Automatic cleanup: Background task removes expired entries
- Comprehensive monitoring: Structured logging and performance metrics
"""

import os
import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, Optional, Any, Callable, Awaitable
from dataclasses import dataclass, asdict
from uuid import uuid4

from ...core.logger.logger_middleware import HealthLogger


@dataclass
class CacheEntry:
    """Cache entry with metadata."""
    response: str
    cached_at: datetime
    expires_at: datetime
    hit_count: int = 0
    service_name: str = ""
    
    def is_expired(self) -> bool:
        """Check if cache entry is expired."""
        return datetime.now() >= self.expires_at
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging."""
        return {
            "response": self.response,
            "cached_at": self.cached_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "hit_count": self.hit_count,
            "service_name": self.service_name,
            "is_expired": self.is_expired()
        }


@dataclass
class CacheStats:
    """Cache statistics for monitoring."""
    total_entries: int = 0
    total_hits: int = 0
    total_misses: int = 0
    total_api_calls: int = 0
    cache_utilization: float = 0.0
    
    def hit_ratio(self) -> float:
        """Calculate cache hit ratio."""
        total_requests = self.total_hits + self.total_misses
        return (self.total_hits / total_requests * 100) if total_requests > 0 else 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            **asdict(self),
            "hit_ratio_percent": round(self.hit_ratio(), 2)
        }


class FitnessCacheManager:
    """Intelligent cache manager for fitness API responses.
    
    This cache only stores successful ("ok") responses to ensure immediate
    detection of service recovery while optimizing performance for healthy services.
    """
    
    def __init__(self):
        """Initialize the cache manager."""
        self.cache: Dict[str, CacheEntry] = {}
        self.stats = CacheStats()
        self.enabled = self._get_env_bool("FITNESS_CACHE_ENABLED", True)
        self.ttl_seconds = int(os.getenv("FITNESS_CACHE_TTL_SECONDS", "3600"))  # 1 hour
        self.max_entries = int(os.getenv("FITNESS_CACHE_MAX_ENTRIES", "100"))
        self.cleanup_interval = int(os.getenv("FITNESS_CACHE_CLEANUP_INTERVAL_SECONDS", "300"))  # 5 minutes
        self._cleanup_task: Optional[asyncio.Task] = None
        
        HealthLogger.info(
            f"FITNESS_CACHE_INIT: enabled={self.enabled}, ttl={self.ttl_seconds}s, "
            f"max_entries={self.max_entries}, cleanup_interval={self.cleanup_interval}s"
        )
    
    def _get_env_bool(self, key: str, default: bool) -> bool:
        """Get boolean environment variable."""
        value = os.getenv(key, str(default)).lower()
        return value in ("true", "1", "yes", "on")
    
    async def get_cached_response(
        self, 
        service_name: str, 
        api_func: Callable[[], Awaitable[str]]
    ) -> str:
        """Get cached response or call API function.
        
        Args:
            service_name: Name of the service being checked
            api_func: Async function that makes the actual API call
            
        Returns:
            str: Response from cache or fresh API call
        """
        correlation_id = str(uuid4())
        start_time = datetime.now()
        
        # If caching is disabled, call API directly
        if not self.enabled:
            return await self._call_api_with_logging(service_name, api_func, correlation_id, start_time, "CACHE_DISABLED")
        
        # Check if we have a valid cached response
        if service_name in self.cache:
            entry = self.cache[service_name]
            
            if entry.is_expired():
                # Cache entry expired
                del self.cache[service_name]
                self.stats.total_entries -= 1
                
                HealthLogger.info(json.dumps({
                    "message": "FITNESS_CACHE_EVENT",
                    "event_type": "CACHE_EXPIRED",
                    "service_name": service_name,
                    "correlation_id": correlation_id,
                    "cached_at": entry.cached_at.isoformat(),
                    "expired_at": entry.expires_at.isoformat(),
                    "hit_count": entry.hit_count,
                    "timestamp": datetime.now().isoformat()
                }))
                
                return await self._call_api_with_logging(service_name, api_func, correlation_id, start_time, "CACHE_EXPIRED")
            else:
                # Cache hit
                entry.hit_count += 1
                self.stats.total_hits += 1
                duration_ms = (datetime.now() - start_time).total_seconds() * 1000
                
                HealthLogger.info(json.dumps({
                    "message": "FITNESS_CACHE_EVENT",
                    "event_type": "CACHE_HIT",
                    "service_name": service_name,
                    "correlation_id": correlation_id,
                    "response": entry.response,
                    "cached_at": entry.cached_at.isoformat(),
                    "expires_at": entry.expires_at.isoformat(),
                    "hit_count": entry.hit_count,
                    "duration_ms": round(duration_ms, 2),
                    "timestamp": datetime.now().isoformat()
                }))
                
                return entry.response
        else:
            # Cache miss
            return await self._call_api_with_logging(service_name, api_func, correlation_id, start_time, "CACHE_MISS")
    
    async def _call_api_with_logging(
        self, 
        service_name: str, 
        api_func: Callable[[], Awaitable[str]], 
        correlation_id: str, 
        start_time: datetime,
        event_type: str
    ) -> str:
        """Call API function with comprehensive logging."""
        try:
            self.stats.total_misses += 1
            self.stats.total_api_calls += 1
            
            # Call the actual API
            response = await api_func()
            duration_ms = (datetime.now() - start_time).total_seconds() * 1000
            
            # Only cache successful responses
            if response == "ok":
                self._cache_response(service_name, response)
                
                HealthLogger.info(json.dumps({
                    "message": "FITNESS_CACHE_EVENT",
                    "event_type": event_type,
                    "service_name": service_name,
                    "correlation_id": correlation_id,
                    "response": response,
                    "cached": True,
                    "cache_ttl_seconds": self.ttl_seconds,
                    "duration_ms": round(duration_ms, 2),
                    "timestamp": datetime.now().isoformat()
                }))
            else:
                # Don't cache failed responses
                HealthLogger.info(json.dumps({
                    "message": "FITNESS_CACHE_EVENT",
                    "event_type": "FAILURE_NOT_CACHED",
                    "service_name": service_name,
                    "correlation_id": correlation_id,
                    "response": response,
                    "cached": False,
                    "reason": "Only successful responses are cached",
                    "duration_ms": round(duration_ms, 2),
                    "timestamp": datetime.now().isoformat()
                }))
            
            return response
            
        except Exception as e:
            duration_ms = (datetime.now() - start_time).total_seconds() * 1000
            
            HealthLogger.info(json.dumps({
                "message": "FITNESS_CACHE_EVENT",
                "event_type": "API_ERROR",
                "service_name": service_name,
                "correlation_id": correlation_id,
                "error": str(e),
                "cached": False,
                "duration_ms": round(duration_ms, 2),
                "timestamp": datetime.now().isoformat()
            }))
            
            raise
    
    def _cache_response(self, service_name: str, response: str) -> None:
        """Cache a successful response."""
        now = datetime.now()
        expires_at = now + timedelta(seconds=self.ttl_seconds)
        
        # Check if we need to cleanup before adding
        if len(self.cache) >= self.max_entries:
            self._cleanup_expired_entries()
        
        entry = CacheEntry(
            response=response,
            cached_at=now,
            expires_at=expires_at,
            hit_count=0,
            service_name=service_name
        )
        
        self.cache[service_name] = entry
        self.stats.total_entries = len(self.cache)
        self.stats.cache_utilization = (len(self.cache) / self.max_entries) * 100
    
    def get_cache_health(self) -> Dict[str, Any]:
        """Get cache health status based on operational state, not performance metrics."""
        
        if not self.enabled:
            status = "degraded"
            message = "Cache is disabled"
        else:
            # Check for actual operational issues
            try:
                # Test basic cache operations
                now = datetime.now()
                test_entry = CacheEntry(
                    response="test",
                    cached_at=now,
                    expires_at=now + timedelta(seconds=1),
                    service_name="health_check_test"
                )
                
                # Test cache can store and retrieve
                test_key = "_health_check_test_"
                self.cache[test_key] = test_entry
                retrieved = self.cache.get(test_key)
                
                # Clean up test entry
                if test_key in self.cache:
                    del self.cache[test_key]
                
                if retrieved is None:
                    status = "unhealthy"
                    message = "Cache storage/retrieval failure"
                elif len(self.cache) >= self.max_entries:
                    status = "degraded" 
                    message = f"Cache at maximum capacity ({len(self.cache)}/{self.max_entries})"
                else:
                    status = "ok"
                    message = "Cache is operational"
                    
            except Exception as e:
                status = "unhealthy"
                message = f"Cache system error: {str(e)}"
        
        total_requests = self.stats.total_hits + self.stats.total_misses
        
        return {
            "status": status,
            "message": message,
            "enabled": self.enabled,
            "operational_metrics": {
                "cache_entries": len(self.cache),
                "max_capacity": self.max_entries,
                "capacity_utilization_percent": round((len(self.cache) / self.max_entries) * 100, 1),
                "background_cleanup_running": self._cleanup_task is not None and not self._cleanup_task.done()
            },
            "cache_config": {
                "ttl_seconds": self.ttl_seconds,
                "max_entries": self.max_entries,
                "cleanup_interval_seconds": self.cleanup_interval
            },
            "performance_metrics": {
                "total_requests": total_requests,
                "cache_hits": self.stats.total_hits,
                "cache_misses": self.stats.total_misses,
                "api_calls_made": self.stats.total_api_calls,
                "hit_ratio_percent": round(self.stats.hit_ratio(), 1) if total_requests > 0 else 0
            },
            "services": {
                name: {
                    "cached_at": entry.cached_at.isoformat(),
                    "expires_at": entry.expires_at.isoformat(),
                    "hit_count": entry.hit_count,
                    "is_expired": entry.is_expired()
                }
                for name, entry in self.cache.items()
            },
            "timestamp": datetime.now().isoformat()
        }
    
    def get_service_cache_status(self, service_name: str) -> Dict[str, Any]:
        """Get cache status for a specific service."""
        if service_name in self.cache:
            entry = self.cache[service_name]
            return {
                "service_name": service_name,
                "cached": True,
                "cache_entry": entry.to_dict(),
                "timestamp": datetime.now().isoformat()
            }
        else:
            return {
                "service_name": service_name,
                "cached": False,
                "message": "No cached response for this service",
                "timestamp": datetime.now().isoformat()
            }
    
    def invalidate_service_cache(self, service_name: str) -> Dict[str, Any]:
        """Invalidate cache for a specific service."""
        if service_name in self.cache:
            entry = self.cache[service_name]
            del self.cache[service_name]
            self.stats.total_entries = len(self.cache)
            self.stats.cache_utilization = (len(self.cache) / self.max_entries) * 100
            
            HealthLogger.info(json.dumps({
                "message": "FITNESS_CACHE_EVENT",
                "event_type": "CACHE_INVALIDATED",
                "service_name": service_name,
                "hit_count": entry.hit_count,
                "timestamp": datetime.now().isoformat()
            }))
            
            return {
                "service_name": service_name,
                "invalidated": True,
                "message": f"Cache invalidated for {service_name}",
                "timestamp": datetime.now().isoformat()
            }
        else:
            return {
                "service_name": service_name,
                "invalidated": False,
                "message": f"No cached response found for {service_name}",
                "timestamp": datetime.now().isoformat()
            }
    
    def clear_cache(self) -> Dict[str, Any]:
        """Clear entire cache."""
        entries_count = len(self.cache)
        self.cache.clear()
        self.stats.total_entries = 0
        self.stats.cache_utilization = (len(self.cache) / self.max_entries) * 100
        
        HealthLogger.info(json.dumps({
            "message": "FITNESS_CACHE_EVENT",
            "event_type": "CACHE_CLEARED",
            "entries_cleared": entries_count,
            "timestamp": datetime.now().isoformat()
        }))
        
        return {
            "cleared": True,
            "entries_cleared": entries_count,
            "message": "All cache entries cleared",
            "timestamp": datetime.now().isoformat()
        }
    
    def _cleanup_expired_entries(self) -> int:
        """Clean up expired cache entries."""
        now = datetime.now()
        expired_services = [
            service_name for service_name, entry in self.cache.items()
            if entry.is_expired()
        ]
        
        for service_name in expired_services:
            del self.cache[service_name]
        
        if expired_services:
            self.stats.total_entries = len(self.cache)
            self.stats.cache_utilization = (len(self.cache) / self.max_entries) * 100
            
            HealthLogger.info(json.dumps({
                "message": "FITNESS_CACHE_CLEANUP",
                "event_type": "EXPIRED_ENTRIES_CLEANED",
                "expired_services": expired_services,
                "cleaned_count": len(expired_services),
                "remaining_entries": len(self.cache),
                "timestamp": now.isoformat()
            }))
        
        return len(expired_services)
    
    async def start_background_cleanup(self) -> None:
        """Start background cleanup task."""
        if self._cleanup_task is None and self.enabled:
            self._cleanup_task = asyncio.create_task(self._background_cleanup_loop())
            HealthLogger.info("FITNESS_CACHE_CLEANUP: Background cleanup task started")
    
    async def stop_background_cleanup(self) -> None:
        """Stop background cleanup task."""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            self._cleanup_task = None
            HealthLogger.info("FITNESS_CACHE_CLEANUP: Background cleanup task stopped")
    
    async def _background_cleanup_loop(self) -> None:
        """Background cleanup loop."""
        while True:
            try:
                await asyncio.sleep(self.cleanup_interval)
                cleaned_count = self._cleanup_expired_entries()
                
                if cleaned_count == 0:
                    HealthLogger.info(json.dumps({
                        "message": "FITNESS_CACHE_CLEANUP",
                        "event_type": "SCHEDULED_CLEANUP",
                        "cleaned_count": 0,
                        "total_entries": len(self.cache),
                        "timestamp": datetime.now().isoformat()
                    }))
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                HealthLogger.error(e, f"Error in cache cleanup: {str(e)}")
                # Continue the loop even if there's an error


# Global cache manager instance
fitness_cache_manager = FitnessCacheManager()
