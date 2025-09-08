"""Service registry for health checks."""
from typing import Dict
from ...core.types.checker_types import CheckFunction
from .health_service import (
    check_health_monitor_health,
    check_fitness_cache_health,
    check_rag_agent_health,
    check_weaviate_health,
    check_sample_condition_health,
    check_litellm_health,
    check_langfuse_health
)

# Registry mapping paths to check functions
health_checks: Dict[str, CheckFunction] = {
    "health": check_health_monitor_health,
    "fitness-cache/health": check_fitness_cache_health,
    "rag-agent-health": check_rag_agent_health,
    "weaviate-health": check_weaviate_health,
    "sample-condition-health": check_sample_condition_health,
    "litellm-health": check_litellm_health,
    "langfuse-health": check_langfuse_health
}
