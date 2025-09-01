"""HTTP client service for health checks."""
import asyncio
import httpx
from typing import Dict, Any, Optional
from ..core.logger.logger_middleware import HealthLogger

class ApiService:
    """HTTP client for making health check requests."""
    
    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self):
        """Async context manager entry."""
        self.client = httpx.AsyncClient(timeout=self.timeout)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.client:
            await self.client.aclose()
    
    async def make_api_call(
        self,
        url: str,
        method: str = "GET",
        headers: Optional[Dict[str, str]] = None,
        data: Optional[Dict[str, Any]] = None,
        timeout: int = 120
    ) -> httpx.Response:
        """
        Make an HTTP API call.
        
        Args:
            url: The URL to make the request to
            method: HTTP method (GET, POST, etc.)
            headers: Optional headers
            data: Optional request data
            timeout: Request timeout in seconds (default: 120 seconds = 2 minutes)
            
        Returns:
            httpx.Response: The response object
            
        Raises:
            httpx.HTTPError: For HTTP-related errors
            Exception: For other errors
        """
        if not self.client:
            raise RuntimeError("ApiService not initialized. Use async context manager.")
        
        HealthLogger.info(f"Making {method} request to {url}")
        
        try:
            # Create a new client with the specified timeout for this request
            async with httpx.AsyncClient(timeout=timeout) as client:
                if method.upper() == "GET":
                    response = await client.get(url, headers=headers)
                elif method.upper() == "POST":
                    response = await client.post(url, headers=headers, json=data)
                elif method.upper() == "PUT":
                    response = await client.put(url, headers=headers, json=data)
                elif method.upper() == "DELETE":
                    response = await client.delete(url, headers=headers)
                else:
                    raise ValueError(f"Unsupported HTTP method: {method}")
                
                # Raise for HTTP errors (4xx, 5xx)
                response.raise_for_status()
                
                HealthLogger.info(f"Request successful: {response.status_code}")
                
                return response
            
        except httpx.HTTPError as e:
            HealthLogger.error(e, f"HTTP error for {method} {url}")
            raise
        except Exception as e:
            HealthLogger.error(e, f"Unexpected error for {method} {url}")
            raise

async def make_api_call(
    url: str,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    data: Optional[Dict[str, Any]] = None,
    timeout: int = 120
) -> httpx.Response:
    """
    Convenience function for making API calls.
    
    Args:
        url: The URL to make the request to
        method: HTTP method (GET, POST, etc.)
        headers: Optional headers
        data: Optional request data
        timeout: Request timeout in seconds (default: 120 seconds = 2 minutes)
        
    Returns:
        httpx.Response: The response object
    """
    async with ApiService(timeout=timeout) as api_service:
        return await api_service.make_api_call(url, method, headers, data, timeout)
