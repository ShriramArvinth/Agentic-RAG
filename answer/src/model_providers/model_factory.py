"""Model factory for routing requests to appropriate providers."""

import logging
from typing import Dict, List
from .base_provider import BaseModelProvider
from .anthropic_provider import AnthropicProvider
from .gemini_provider import GeminiProvider
from error_logger import Error, Info, Severity, log_error, log_info


logger = logging.getLogger(__name__)


class ModelFactory:
    """Factory class for managing different model providers."""
    
    def __init__(self):
        """Initialize the model factory with available providers."""
        self.providers: List[BaseModelProvider] = []
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Initialize all available providers."""
        try:
            # Initialize Anthropic provider
            anthropic_provider = AnthropicProvider()
            self.providers.append(anthropic_provider)
            log_info(Info(
                module="answer.model_factory",
                message="Anthropic provider initialized"
            ))
        except Exception as e:
            logger.warning(f"Failed to initialize Anthropic provider: {e}")
        
        try:
            # Initialize Gemini provider
            gemini_provider = GeminiProvider()
            self.providers.append(gemini_provider)
            log_info(Info(
                module="answer.model_factory", 
                message="Gemini provider initialized"
            ))
        except Exception as e:
            logger.warning(f"Failed to initialize Gemini provider: {e}")
    
    def get_provider_for_model(self, model: str) -> BaseModelProvider:
        """
        Get the appropriate provider for a given model.
        
        Args:
            model: The model name/identifier
            
        Returns:
            The provider that supports the model
            
        Raises:
            ValueError: If no provider supports the model
        """
        for provider in self.providers:
            if provider.is_supported_model(model):
                return provider
        
        # Log available providers for debugging
        provider_types = [type(provider).__name__ for provider in self.providers]
        error_msg = f"No provider found for model '{model}'. Available providers: {provider_types}"
        
        log_error(
            Error(
                module="answer.model_factory",
                code=102,
                description=error_msg,
                exception=ValueError(error_msg)
            ),
            Severity.ERROR
        )
        
        raise ValueError(error_msg)
    
    def generate_response(self, model: str, system_prompt: str, user_prompt: str) -> str:
        """
        Generate a response using the appropriate provider for the model.
        
        Args:
            model: The model name/identifier
            system_prompt: System prompt for the model
            user_prompt: User prompt for the model
            
        Returns:
            Generated response text
        """
        provider = self.get_provider_for_model(model)
        return provider.generate_response(model, system_prompt, user_prompt)
