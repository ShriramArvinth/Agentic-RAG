"""Main controller for health check endpoints."""
from datetime import datetime
from fastapi import HTTPException
from fastapi.responses import JSONResponse
from ..core.types.checker_types import CheckFunction, HealthResponse
from ..core.logger.logger_middleware import HealthLogger

async def controller_handler(service: str, check: CheckFunction) -> JSONResponse:
    """
    Handle health check requests.
    
    Args:
        service: Name of the service being checked
        check: The check function to execute
        
    Returns:
        JSONResponse: Health check response
    """
    try:
        HealthLogger.info(f"Starting health check for {service}")
        
        # Execute the health check
        result = await check()
        
        HealthLogger.info(f"Health check completed successfully for {service}")
        
        response = HealthResponse(
            service=service,
            status="healthy",
            timestamp=datetime.utcnow().isoformat(),
            correlation_id="auto-generated"
        )
        
        return JSONResponse(
            status_code=200,
            content=response.model_dump()
        )
        
    except Exception as err:
        HealthLogger.error(
            err, 
            f"Health check failed for {service}"
        )
        
        response = HealthResponse(
            service=service,
            status="unhealthy",
            timestamp=datetime.utcnow().isoformat(),
            correlation_id="auto-generated"
        )
        
        return JSONResponse(
            status_code=500,
            content=response.model_dump()
        )
