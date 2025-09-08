"""Health check service implementations."""
import os
from datetime import datetime
from ...core.types.checker_types import CheckFunction
from ...core.logger.logger_middleware import HealthLogger
from ...services.api_service import make_api_call
from ..fitness.cache_monitoring import get_cache_health_status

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


async def check_fitness_cache_health() -> str:
    """
    Health check for the fitness response cache system.
    
    This checks the operational health of the cache system itself,
    not performance metrics like hit ratios.
    
    Returns:
        str: "ok" if healthy, raises exception if unhealthy
    """
    HealthLogger.info("Fitness cache health check started")
    
    try:
        cache_health = get_cache_health_status()
        status = cache_health.get("status", "unknown")
        
        if status == "ok":
            HealthLogger.info("Fitness cache health check completed successfully")
            return "ok"
        elif status == "degraded":
            # Degraded is still operational, just not optimal
            message = cache_health.get("message", "Cache is degraded but operational")
            HealthLogger.info(f"Fitness cache is degraded but operational: {message}")
            return "ok"  # Still return ok for degraded as it's operational
        else:
            # Only fail health check for actual operational failures
            error_msg = cache_health.get("message", "Cache health check failed")
            HealthLogger.error(Exception(error_msg), f"Fitness cache health check failed: {error_msg}")
            raise Exception(f"Fitness cache unhealthy: {error_msg}")
            
    except Exception as e:
        error_msg = f"Fitness cache health check error: {str(e)}"
        HealthLogger.error(e, error_msg)
        raise Exception(error_msg)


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

async def check_sample_condition_health() -> str:
    """
    Health check for the Sample Condition service.

    Returns:
        str: "ok" if healthy, raises exception if unhealthy
    """
    HealthLogger.info("Sample Condition health check started")

    # Get Sample Condition URL from environment or use default
    sample_condition_url = os.getenv("SAMPLE_CONDITION_HEALTH_URL", "")

    try:
        response = await make_api_call(sample_condition_url, timeout=30)

        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "healthy":
                HealthLogger.info("Sample Condition health check completed successfully")
                return "ok"
            else:
                error_msg = f"Sample Condition returned unhealthy status: {data}"
                HealthLogger.error(Exception(error_msg), error_msg)
                raise Exception(f"Sample Condition unhealthy: {data}")
        else:
            error_msg = f"Sample Condition health check failed with status {response.status_code}"
            HealthLogger.error(Exception(error_msg), error_msg)
            raise Exception(error_msg)

    except Exception as e:
        error_msg = f"Sample Condition health check error: {str(e)}"
        HealthLogger.error(e, error_msg)
        raise Exception(error_msg)

async def check_litellm_health() -> str:
    """
    Health check for the LiteLLM deployment.

    Returns:
        str: "ok" if healthy, raises exception if unhealthy
    """
    HealthLogger.info("LiteLLM health check started")

    # Get LiteLLM URL from environment or use default
    litellm_url = os.getenv("LITELLM_HEALTH_URL", "")

    try:
        response = await make_api_call(litellm_url, timeout=30)

        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "healthy":
                HealthLogger.info("LiteLLM health check completed successfully")
                return "ok"
            else:
                error_msg = f"LiteLLM returned unhealthy status: {data}"
                HealthLogger.error(Exception(error_msg), error_msg)
                raise Exception(f"LiteLLM unhealthy: {data}")
        else:
            error_msg = f"LiteLLM health check failed with status {response.status_code}"
            HealthLogger.error(Exception(error_msg), error_msg)
            raise Exception(error_msg)

    except Exception as e:
        error_msg = f"LiteLLM health check error: {str(e)}"
        HealthLogger.error(e, error_msg)
        raise Exception(error_msg)
    
async def check_langfuse_health() -> str:
    """
    Health check for the LangFuse deployment.

    Returns:
        str: "ok" if healthy, raises exception if unhealthy
    """
    HealthLogger.info("LangFuse health check started")

    # Get LangFuse URL from environment or use default
    langfuse_url = os.getenv("LANGFUSE_HEALTH_URL", "")

    try:
        response = await make_api_call(langfuse_url, timeout=30)

        if response.status_code == 200:
            data = response.json()
            if data.get("status") == "healthy":
                HealthLogger.info("LangFuse health check completed successfully")
                return "ok"
            else:
                error_msg = f"LangFuse returned unhealthy status: {data}"
                HealthLogger.error(Exception(error_msg), error_msg)
                raise Exception(f"LangFuse unhealthy: {data}")
        else:
            error_msg = f"LangFuse health check failed with status {response.status_code}"
            HealthLogger.error(Exception(error_msg), error_msg)
            raise Exception(error_msg)

    except Exception as e:
        error_msg = f"LangFuse health check error: {str(e)}"
        HealthLogger.error(e, error_msg)
        raise Exception(error_msg)