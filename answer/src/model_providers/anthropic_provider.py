"""Anthropic model provider."""

import os
import logging
from typing import Dict, Any
from anthropic import Anthropic
from .base_provider import BaseModelProvider
from error_logger import Error, Info, Severity, log_error, log_info


logger = logging.getLogger(__name__)


class AnthropicProvider(BaseModelProvider):
    """Provider for Anthropic Claude models."""
    
    def __init__(self):
        """Initialize Anthropic client."""
        self.client = None
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize the Anthropic client."""
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            log_error(
                Error(
                    module="answer.anthropic_provider",
                    code=100,
                    description="ANTHROPIC_API_KEY environment variable not set",
                    exception=Exception("ANTHROPIC_API_KEY environment variable not set")
                ),
                Severity.ERROR
            )
            raise RuntimeError("ANTHROPIC_API_KEY environment variable not set")
        
        self.client = Anthropic(api_key=api_key)
        log_info(Info(
            module="answer.anthropic_provider",
            message="Anthropic client initialized successfully"
        ))
    
    def generate_response(self, model: str, system_prompt: str, user_prompt: str) -> str:
        """
        Generate a response using Anthropic Claude models.
        
        Args:
            model: The Anthropic model name (e.g., 'claude-3-sonnet-20240229')
            system_prompt: System prompt for the model
            user_prompt: User prompt for the model
            
        Returns:
            Generated response text
        """
        try:
            if not self.client:
                self._initialize_client()
            
            response = self.client.messages.create(
                model=model,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=1024
            )
            
            answer = response.content[0].text
            log_info(Info(
                module="answer.anthropic_provider",
                message=f"Anthropic response generated successfully for model: {model}"
            ))
            return answer
            
        except Exception as e:
            log_error(
                Error(
                    module="answer.anthropic_provider",
                    code=101,
                    description=f"Error generating response with Anthropic model {model}: {str(e)}",
                    exception=e
                ),
                Severity.ERROR
            )
            raise
    
    def is_supported_model(self, model: str) -> bool:
        """
        Check if the model is supported by Anthropic.
        
        Args:
            model: The model name/identifier
            
        Returns:
            True if supported, False otherwise
        """
        # Common Anthropic model patterns
        anthropic_models = [
            "claude-sonnet-4-20250514",
            "claude-3-7-sonnet-20250219",
            "claude-3-5-sonnet-20241022",
            "claude-3-5-haiku-20241022"
        ]
        
        return any(model_name in model.lower() for model_name in anthropic_models)
