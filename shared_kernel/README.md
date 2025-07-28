# Shared Kernel Module

This is a common library containing utilities and services used across all modules.

## Core Components

-   **Configuration Management** (`fetch_configs.py`): 
    - Fetches and manages configurations from local and Google Cloud Storage
    - Handles authentication with GCP
    - Maintains configuration caching through singleton pattern

-   **Model Management** (`model_manager.py`):
    - Handles loading and lifecycle of LLMs and embedding models
    - Provides singleton management for embedding models to avoid reload overhead
    - Supports HuggingFace embeddings and cross-encoders

-   **Error Logging** (`error_logger.py`):
    - Provides a standardized way to log errors with severity levels
    - Includes structured error codes and descriptions
    - Supports detailed error context and exception tracking

-   **Singleton Store** (`singleton_store.py`):
    - Manages shared resources like model clients to avoid redundant initializations
    - Handles file contents and configuration caching
    - Maintains shared state for subdomain graphs
    
## Requirements

- Python 3.11+
- Google Cloud Storage access for config management
- Access to LLM and embedding model services
