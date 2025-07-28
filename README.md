# icliniq-intelli-rag

This is a Retrieval-Augmented Generation (RAG) agent designed to be modular, configurable, and agnostic to the underlying product. It leverages multiple retrieval strategies to provide accurate and comprehensive answers to user queries.

## Core Concepts

The system employs a multi-strategy approach to answer user queries. When a query is received, it is processed in parallel by three different retrieval strategies:

1.  **As-is Query**: The original user query is used directly to retrieve relevant documents.
2.  **Query Expansion (QE)**: The user query is expanded by a Large Language Model (LLM) to be more comprehensive, aiming to retrieve a broader set of relevant documents.
3.  **Hypothetical Document Embeddings (HyDE)**: An LLM generates a hypothetical answer to the user's query. This hypothetical answer is then used to retrieve documents that are semantically similar to it.

The documents (chunks) retrieved from these strategies are combined, re-ranked for relevance, and then fed into a final LLM to generate a coherent and accurate answer. The entire workflow is orchestrated as a graph using LangGraph.

## System Architecture

The project is divided into several distinct modules, each with a specific responsibility:

### 1. RAG Agent (`rag_agent`)

This is the central component that orchestrates the entire RAG process.

-   **Graph Orchestration**: It uses **LangGraph** to define and execute the complex RAG workflow, from query processing to final answer generation. `graph_handler.py` manages the graph execution.
-   **API Layer**: It exposes the RAG pipeline as a streaming API using FastAPI (`serve_graph.py`).
-   **RAG Strategies**: It contains the implementations for the different nodes in the graph, including the three retrieval strategies (`normal_query_node.py`, `query_enrichment_node.py`, `hyde_node.py`), chunk combination (`combiner_node.py`), re-ranking (`rerank_chunks_node.py`), and answer generation (`answer_node.py`).
-   **Supplementary Features**: It also handles the generation of follow-up questions and chat titles (`answer_extra_node.py`).

### 2. AI Search Module (`ai_search_module`)

This module is responsible for the "retrieval" part of the RAG system.

-   **Retriever Logic**: It encapsulates the logic for fetching relevant document chunks from the vector store based on the query embeddings (`retriever_logic.py`).
-   **Vector Store Abstraction**: It provides an abstraction over the underlying vector database (Weaviate).

### 3. AI Answer Module (`ai_answer_module`)

This module is responsible for the "generation" part of the RAG system.

-   **Answer Generation**: It takes the retrieved context and the original query to generate a final, synthesized answer using an LLM (`answer.py`).

### 4. Indexer (`indexer`)

This module handles the ingestion and indexing of documents into the vector store.

-   **Indexing Pipeline**: It defines a complete pipeline (`indexing_pipeline.py`) that:
    -   Fetches documents (`document_fetch.py`).
    -   Chunks them into smaller pieces (`chunk_data.py`).
    -   Extracts metadata (`custom_metadata_extractors.py`).
    -   Generates embeddings and stores them in **Weaviate** (`weaviate_vectorstore.py`).

### 5. Shared Kernel (`shared_kernel`)

This is a common library containing utilities and services used across all modules.

-   **Configuration Management**: Fetches and manages configurations (`fetch_configs.py`).
-   **Model Management**: Handles the loading and lifecycle of LLMs and embedding models (`model_manager.py`).
-   **Error Logging**: Provides a standardized way to log errors (`error_logger.py`).
-   **Singleton Store**: Manages shared resources like model clients to avoid redundant initializations (`singleton_store.py`).

## Key Features

-   **Multi-Strategy Retrieval**: Improves recall and relevance by using three different retrieval strategies.
-   **Configurable**: The system is highly configurable. Prompts, model settings, and strategy biases can be adjusted through configuration files.
-   **Streaming Support**: Responses are streamed back to the client, providing a better user experience.
-   **Structured Output**: Can produce structured JSON responses for easier integration with other systems.
-   **Supplementary Features**: Enhances the user experience with features like follow-up question generation and chat title creation.

## Configuration

The entire RAG pipeline is driven by a `config.json` file, making the system highly adaptable. This file allows for fine-grained control over the behavior of the agent without changing any code.

Key configurable aspects include:

*   **Retrieval Strategies**: Independently enable or disable the Query Expansion (QE) and Hypothetical Document Embeddings (HyDE) strategies.
*   **Retrieval Parameters**: For each strategy (including the default query), specify the vector store, the number of documents to retrieve (`top_k`), and the embedding model to use.
*   **LLM Prompts**: Customize the prompts for every step that involves an LLM, including query expansion, HyDE, and final answer generation.
*   **LLM Models**: Define which LLM to use for each step (e.g., HyDE, query enrichment, final answer), including model-specific parameters like temperature.
*   **Supplementary Features**: Toggle features like the generation of follow-up questions and chat titles.
*   **UI Elements**: Control additional actions available to the user, such as an "Ask a Doctor" call-to-action.