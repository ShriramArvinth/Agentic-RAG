"""Configuration loader for health monitor services."""
import json
import os
from pathlib import Path
from typing import Dict, Any
from ..core.types.checker_types import CheckFunctionApis

class ServicesConfig:
    """Configuration loader for health check services."""
    
    def __init__(self):
        self.config_dir = Path(__file__).parent.parent / "shared" / "config"
        self._health_config: CheckFunctionApis | None = None
        self._fitness_config: CheckFunctionApis | None = None
    
    @property
    def health_functions(self) -> CheckFunctionApis:
        """Load health configuration."""
        if self._health_config is None:
            config_path = self.config_dir / "health.config.json"
            if config_path.exists():
                with open(config_path, 'r') as f:
                    data = json.load(f)
                    self._health_config = CheckFunctionApis(**data)
            else:
                # Default configuration if file doesn't exist
                self._health_config = CheckFunctionApis(routes=[
                    {"path": "health", "name": "Health-Monitor"}
                ])
        return self._health_config
    
    @property
    def fitness_functions(self) -> CheckFunctionApis:
        """Load fitness configuration."""
        if self._fitness_config is None:
            config_path = self.config_dir / "fitness.config.json"
            if config_path.exists():
                with open(config_path, 'r') as f:
                    data = json.load(f)
                    self._fitness_config = CheckFunctionApis(**data)
            else:
                # Default empty configuration if file doesn't exist
                self._fitness_config = CheckFunctionApis(routes=[])
        return self._fitness_config

# Global configuration instance
services_config = ServicesConfig()
