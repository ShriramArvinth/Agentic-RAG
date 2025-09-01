"""Service registry for fitness health checks."""
from typing import Dict
from ...core.types.checker_types import CheckFunction
# Import fitness functions as they are implemented
# from .fitness_service import (
#     check_fitness_service_health,
# )

# Registry mapping paths to check functions
# Developers will populate this as they add fitness health checks
fitness_checks: Dict[str, CheckFunction] = {
    # Example:
    # "fitness-service/health": check_fitness_service_health,
}
