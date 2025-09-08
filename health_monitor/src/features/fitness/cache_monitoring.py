"""Cache monitoring utilities for fitness health checks."""

from typing import Dict, Any
from datetime import datetime

from ...core.cache.fitness_cache import fitness_cache_manager
from ...core.logger.logger_middleware import HealthLogger


def get_cache_health_status() -> Dict[str, Any]:
    """Get comprehensive cache health status."""
    try:
        return fitness_cache_manager.get_cache_health()
    except Exception as e:
        HealthLogger.error(e, f"Error getting cache health status: {str(e)}")
        return {
            "status": "unhealthy",
            "message": f"Error retrieving cache health: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }


def get_cache_statistics() -> Dict[str, Any]:
    """Get cache performance statistics."""
    try:
        cache_health = fitness_cache_manager.get_cache_health()
        return {
            "operational_metrics": cache_health.get("operational_metrics", {}),
            "performance_metrics": cache_health.get("performance_metrics", {}),
            "service_summary": {
                "total_services": len(cache_health.get("services", {})),
                "cached_services": len([s for s in cache_health.get("services", {}).values() if not s.get("is_expired", True)]),
                "expired_services": len([s for s in cache_health.get("services", {}).values() if s.get("is_expired", False)])
            },
            "cache_config": cache_health.get("cache_config", {}),
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        HealthLogger.error(e, f"Error getting cache statistics: {str(e)}")
        return {
            "error": f"Error retrieving cache statistics: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }


def get_service_cache_info(service_name: str) -> Dict[str, Any]:
    """Get cache information for a specific service."""
    try:
        return fitness_cache_manager.get_service_cache_status(service_name)
    except Exception as e:
        HealthLogger.error(e, f"Error getting service cache info for {service_name}: {str(e)}")
        return {
            "service_name": service_name,
            "error": f"Error retrieving cache info: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }


def invalidate_service_cache(service_name: str) -> Dict[str, Any]:
    """Invalidate cache for a specific service."""
    try:
        return fitness_cache_manager.invalidate_service_cache(service_name)
    except Exception as e:
        HealthLogger.error(e, f"Error invalidating cache for {service_name}: {str(e)}")
        return {
            "service_name": service_name,
            "invalidated": False,
            "error": f"Error invalidating cache: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }


def clear_all_cache() -> Dict[str, Any]:
    """Clear entire fitness cache."""
    try:
        return fitness_cache_manager.clear_cache()
    except Exception as e:
        HealthLogger.error(e, f"Error clearing cache: {str(e)}")
        return {
            "cleared": False,
            "error": f"Error clearing cache: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }


async def start_cache_background_tasks() -> Dict[str, Any]:
    """Start cache background maintenance tasks."""
    try:
        await fitness_cache_manager.start_background_cleanup()
        return {
            "started": True,
            "message": "Cache background cleanup task started",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        HealthLogger.error(e, f"Error starting cache background tasks: {str(e)}")
        return {
            "started": False,
            "error": f"Error starting background tasks: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }


async def stop_cache_background_tasks() -> Dict[str, Any]:
    """Stop cache background maintenance tasks."""
    try:
        await fitness_cache_manager.stop_background_cleanup()
        return {
            "stopped": True,
            "message": "Cache background cleanup task stopped",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        HealthLogger.error(e, f"Error stopping cache background tasks: {str(e)}")
        return {
            "stopped": False,
            "error": f"Error stopping background tasks: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }
