"""Fitness health check routes."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from ..controller import controller_handler
from ...config.services_config import services_config
from .service_registry import fitness_checks
from .cache_monitoring import (
    get_cache_health_status,
    get_cache_statistics,
    get_service_cache_info,
    invalidate_service_cache,
    clear_all_cache
)
from ...core.logger.logger_middleware import HealthLogger

def create_fitness_routes() -> APIRouter:
    """Create fitness health check routes."""
    router = APIRouter()
    
    # Get fitness configuration
    fitness_functions = services_config.fitness_functions
    
    for route in fitness_functions.routes:
        path = route.path
        name = route.name
        
        # Get the check function from registry
        check = fitness_checks.get(path)
        if not check:
            raise ValueError(f"No fitness health check for path {path}")
        
        # Create route handler
        async def route_handler(service_name: str = name, check_func = check):
            return await controller_handler(service_name, check_func)
        
        # Add route to router
        router.add_api_route(
            f"/{path}",
            route_handler,
            methods=["GET"],
            name=f"fitness_check_{path.replace('/', '_').replace('-', '_')}",
            response_class=JSONResponse
        )    

    return router
