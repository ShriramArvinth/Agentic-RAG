"""Gemini model provider."""

import os
import json
import logging
from pathlib import Path
from typing import Dict, Any
import vertexai
from google.oauth2 import service_account
from vertexai.generative_models import GenerativeModel
from vertexai.generative_models._generative_models import Content, Part, GenerationConfig
from .base_provider import BaseModelProvider
from error_logger import Error, Info, Severity, log_error, log_info


logger = logging.getLogger(__name__)


class GeminiProvider(BaseModelProvider):
    """Provider for Google Gemini models."""
    
    def __init__(self):
        """Initialize Gemini client."""
        self.initialized = False
        self._initialize_vertex_ai()
    
    def _initialize_vertex_ai(self, service_acc: int = None):
        """
        Initialize Vertex AI client.
        
        Args:
            service_acc: Service account number (optional)
        """
        try:
            current_file = Path(__file__)
            secrets_dir = current_file.parent.parent.parent/ "secrets"
            service_account_file_path = secrets_dir / f"service_account{service_acc if service_acc else ''}.json"
            
            if not service_account_file_path.exists():
                raise FileNotFoundError(f"Service account file not found at {service_account_file_path}")
            
            with open(service_account_file_path, 'r') as f:
                service_account_info = json.load(f)
                project_id = service_account_info.get("project_id")
            
            if not project_id:
                raise ValueError("project_id not found in service account file")
            
            vertexai.init(
                project=project_id,
                location="us-central1",
                credentials=service_account.Credentials.from_service_account_file(
                    filename=str(service_account_file_path)
                )
            )
            
            self.initialized = True
            log_info(Info(
                module="answer.gemini_provider",
                message=f"Vertex AI initialized successfully for project: {project_id}"
            ))
            
        except Exception as e:
            log_error(
                Error(
                    module="answer.gemini_provider",
                    code=100,
                    description=f"Error initializing Vertex AI: {str(e)}",
                    exception=e
                ),
                Severity.ERROR
            )
            raise
    
    def _get_generative_model(self, model_name: str) -> GenerativeModel:
        """
        Get a GenerativeModel instance for the specified model.
        
        Args:
            model_name: The Gemini model name
            
        Returns:
            GenerativeModel instance
        """
        if not self.initialized:
            self._initialize_vertex_ai()
        
        return GenerativeModel(model_name=model_name)
    
    def generate_response(self, model: str, system_prompt: str, user_prompt: str) -> str:
        """
        Generate a response using Google Gemini models.
        
        Args:
            model: The Gemini model name (e.g., 'gemini-2.0-flash-exp', 'gemini-pro')
            system_prompt: System prompt for the model (Note: Gemini handles this differently)
            user_prompt: User prompt for the model
            
        Returns:
            Generated response text
        """
        try:
            generative_model = self._get_generative_model(model)
            
            # Combine system and user prompts since Gemini doesn't have separate system instruction in this setup
            # In production, you might want to use system_instruction parameter in GenerativeModel constructor
            combined_prompt = f"{system_prompt}\n\nUser: {user_prompt}"
            
            parameters = GenerationConfig(
                temperature=0.9,
                top_p=0.9,
                top_k=40,
                candidate_count=1,
                max_output_tokens=8192,
                stop_sequences=["STOP!"],
            )
            
            response = generative_model.generate_content(
                contents=[
                    Content(role="user", parts=[Part.from_text(combined_prompt)]),
                ],
                generation_config=parameters,
                stream=False
            )
            
            answer = response.text
            log_info(Info(
                module="answer.gemini_provider",
                message=f"Gemini response generated successfully for model: {model}"
            ))
            return answer
            
        except Exception as e:
            log_error(
                Error(
                    module="answer.gemini_provider",
                    code=101,
                    description=f"Error generating response with Gemini model {model}: {str(e)}",
                    exception=e
                ),
                Severity.ERROR
            )
            raise
    
    def is_supported_model(self, model: str) -> bool:
        """
        Check if the model is supported by Gemini.
        
        Args:
            model: The model name/identifier
            
        Returns:
            True if supported, False otherwise
        """
        # Common Gemini model patterns
        gemini_models = [
            "gemini-2.5-pro-preview-05-06",
            "gemini-2.5-flash-preview-05-20",
            "gemini-2.0-flash"
        ]
        
        return any(model_name in model.lower() for model_name in gemini_models)
