# ai_search Retriever

This package provides retrieval utilities and logic for AI-powered search using vector databases (Weaviate) and embedding models. It is designed for integration with larger AI and RAG (Retrieval-Augmented Generation) systems.

## Features
- Modular retriever logic for Weaviate vector store
- Configurable via Google Cloud Storage
- Embedding support via HuggingFace
- Error logging and configuration utilities

## Structure
- `src/ai_search/`: Main package code
- `pyproject.toml`: Build and dependency configuration
- `README.md`: This documentation

## Installation
From the `retriever` directory:
```bash
pip install .
```

## Usage
Import the relevant modules in your Python code:
```python
from ai_search.retriever_logic import WeaviateRetriever
```

## Requirements
- Python 3.11+
- See `pyproject.toml` for dependencies