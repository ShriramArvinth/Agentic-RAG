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
    print("HEALTH_URL=============================", rag_agent_url)

    try:
        response = await make_api_call(rag_agent_url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "healthy":
                HealthLogger.info("RAG Agent health check completed successfully")
                return "ok"
            else:
                HealthLogger.error(f"RAG Agent returned unhealthy status: {data}")
                raise Exception(f"RAG Agent unhealthy: {data}")
        else:
            HealthLogger.error(f"RAG Agent health check failed with status {response.status_code}")
            raise Exception(f"RAG Agent health check failed with status {response.status_code}")
                
    except Exception as e:
        HealthLogger.error(f"RAG Agent health check error: {str(e)}")
        raise Exception(f"RAG Agent health check error: {str(e)}")
