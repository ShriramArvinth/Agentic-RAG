"""Service registry for health checks."""
from typing import Dict
from ...core.types.checker_types import CheckFunction
from .health_service import (
    check_health_monitor_health,
    # check_directus_health,       # Uncomment when implementing
    # check_typesense_health       # Uncomment when implementing
)

# Registry mapping paths to check functions
health_checks: Dict[str, CheckFunction] = {
    "health": check_health_monitor_health,
}
