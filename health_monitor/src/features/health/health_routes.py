"""Health check routes."""
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from ..controller import controller_handler
from ...config.services_config import services_config
from .service_registry import health_checks
from ...core.logger.logger_middleware import HealthLogger

def create_health_routes() -> APIRouter:
    """Create health check routes."""
    router = APIRouter()
    
    # Get health configuration
    health_functions = services_config.health_functions
    
    for route in health_functions.routes:
        path = route.path
        name = route.name
        
        # Get the check function from registry
        check = health_checks.get(path)
        if not check:
            raise ValueError(f"No health check for path {path}")
        
        # Create route handler
        async def route_handler(service_name: str = name, check_func = check):
            return await controller_handler(service_name, check_func)
        
        # Add route to router
        router.add_api_route(
            f"/{path}",
            route_handler,
            methods=["GET"],
            name=f"health_check_{path.replace('/', '_')}",
            response_class=JSONResponse
        )
    
    return router
