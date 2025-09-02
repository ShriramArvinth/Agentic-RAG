"""Health check service implementations."""
import os
from datetime import datetime
from ...core.types.checker_types import CheckFunction
from ...core.logger.logger_middleware import HealthLogger
from ...services.api_service import make_api_call

async def check_health_monitor_health() -> str:
    """
    Basic self-health check for the health monitor service.
    
    Returns:
        str: "ok" if healthy
    """
    HealthLogger.info("Health monitor self-check started")
    
    # Basic health checks can be added here:
    # - Check memory usage
    # - Check disk space
    # - Check database connections
    # - etc.
    
    # For now, just return "ok"
    HealthLogger.info("Health monitor self-check completed successfully")
    return "ok"


async def check_rag_agent_health() -> str:
    """
    Health check for the RAG Agent service.
    
    Returns:
        str: "ok" if healthy, raises exception if unhealthy
    """
    HealthLogger.info("RAG Agent health check started")
    
    # Get RAG Agent URL from environment or use default
    rag_agent_url = os.getenv("RAG_AGENT_HEALTH_URL", "")

    try:
        response = await make_api_call(rag_agent_url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "healthy":
                HealthLogger.info("RAG Agent health check completed successfully")
                return "ok"
            else:
                error_msg = f"RAG Agent returned unhealthy status: {data}"
                HealthLogger.error(Exception(error_msg), error_msg)
                raise Exception(f"RAG Agent unhealthy: {data}")
        else:
            error_msg = f"RAG Agent health check failed with status {response.status_code}"
            HealthLogger.error(Exception(error_msg), error_msg)
            raise Exception(error_msg)
                
    except Exception as e:
        error_msg = f"RAG Agent health check error: {str(e)}"
        HealthLogger.error(e, error_msg)
        raise Exception(error_msg)


async def check_weaviate_health() -> str:
    """
    Health check for the Weaviate service.
    
    Returns:
        str: "ok" if healthy, raises exception if unhealthy
    """
    print("Starting Weaviate health check...")
    HealthLogger.info("Weaviate health check started")
    
    # Get Weaviate health URL from environment or use default
    weaviate_health_url = os.getenv("WEAVIATE_HEALTH_URL", "")
    print(f"Weaviate health URL: {weaviate_health_url}")
    
    if not weaviate_health_url:
        error_msg = "WEAVIATE_HEALTH_URL environment variable not set"
        print(f"Error: {error_msg}")
        HealthLogger.error(Exception(error_msg), error_msg)
        raise Exception(error_msg)

    try:
        response = await make_api_call(weaviate_health_url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data and data.get("status") in ["healthy", "degraded"]:
                # Consider both healthy and degraded as acceptable
                status_msg = f"Weaviate status: {data.get('status')}"
                if data.get("status") == "degraded":
                    status_msg += f" (warning: {data.get('warning', 'No details')})"
                HealthLogger.info(f"Weaviate health check completed: {status_msg}")
                return "ok"
            else:
                error_msg = f"Weaviate returned unhealthy status: {data}"
                HealthLogger.error(Exception(error_msg), error_msg)
                raise Exception(f"Weaviate unhealthy: {data}")
        else:
            error_msg = f"Weaviate health check failed with status {response.status_code}"
            print(f"Error: {error_msg}")
            HealthLogger.error(Exception(error_msg), error_msg)
            raise Exception(error_msg)
                
    except Exception as e:
        error_msg = f"Weaviate health check error: {str(e)}"
        print(f"Exception: {error_msg}")
        HealthLogger.error(e, error_msg)
        raise Exception(error_msg)
