"""Base model provider interface."""

from abc import ABC, abstractmethod
from typing import Dict, Any


class BaseModelProvider(ABC):
    """Abstract base class for model providers."""
    
    @abstractmethod
    def generate_response(self, model: str, system_prompt: str, user_prompt: str) -> str:
        """
        Generate a response from the model.
        
        Args:
            model: The model name/identifier
            system_prompt: System prompt for the model
            user_prompt: User prompt for the model
            
        Returns:
            Generated response text
        """
        pass
    
    @abstractmethod
    def is_supported_model(self, model: str) -> bool:
        """
        Check if the model is supported by this provider.
        
        Args:
            model: The model name/identifier
            
        Returns:
            True if supported, False otherwise
        """
        pass
