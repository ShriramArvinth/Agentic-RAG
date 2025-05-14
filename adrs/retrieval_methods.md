# Introduce Flexible Multi-Method Retrieval System

## Status

Proposed

## Context

Our current system relies on a primary method for retrieving information from the knowledge base to provide context for the answer service. While functional, this method may not fully leverage the richness and varied structure of our data (text content, metadata, features, potential graph relationships). We have identified opportunities to improve retrieval effectiveness and flexibility by incorporating different types of information and retrieval strategies. Specifically, there is a need to:

1.  Utilize extracted metadata and LLM-derived "features" for more targeted retrieval.
2.  Incorporate Graph RAG capabilities.
3.  Allow different retrieval strategies to be used independently or in combination.
4.  Provide a clear interface (endpoints) for accessing these different retrieval modes.

Improving retrieval will lead to better quality context provided to the answer service, potentially improving the accuracy and relevance of generated answers.

## Decision

We will implement a multi-method retrieval system, accessible via distinct API endpoints, offering vanilla retrieval, metadata/feature-based retrieval, and Graph RAG retrieval.

Specifically:

1.  **Data Preparation:**
    *   For text chunks, we will extract standard metadata (e.g., using LlamaIndex's inbuilt capabilities): chunk summary, sample questions and answers, chunk title, keywords.
    *   Additionally, we will use an LLM to extract specific "features" from chunks, such as symptoms, drugs, and diseases, and store these alongside the chunk as metadata.
    *   Where applicable, knowledge will also be represented and queryable as a graph structure for Graph RAG.

2.  **Retrieval Methods:** We will support the following distinct retrieval strategies:
    *   **Vanilla Retrieval:** Standard retrieval based on the user's query against the primary text index (e.g., vector similarity, keyword search).
    *   **Metadata & Features Retrieval:** Retrieval specifically targeting the extracted metadata and features. This can involve querying based on keywords in metadata, filtering by specific feature values (symptoms, drugs, etc.), by using an LLM to formulate a metadata query from the user's natural language query.
    *   **Graph RAG Retrieval:** Retrieval that leverages the graph structure to find relevant nodes and relationships.

3.  **System Architecture:** These retrieval methods will be exposed via separate, dedicated API endpoints:
    *   One endpoint for Vanilla Retrieval.
    *   One endpoint for Metadata & Features Retrieval.
    *   One endpoint for Graph RAG Retrieval.

4.  **Query Orchestration:** The system can be designed to:
    *   Call a single, specific retrieval endpoint based on configuration or initial query analysis.
    *   Call multiple endpoints concurrently or sequentially.
    *   Use an LLM to determine which endpoint(s) to call and how to combine results based on the user's query.

5.  **Output:** Data retrieved from any of these methods will be aggregated and passed as context to the answer service.

## Consequences

*    **Increased Flexibility:** Provides multiple powerful ways to query the knowledge base, allowing for more targeted and potentially more relevant retrieval depending on the query type.
*    **Improved Context:** Enabling the use of metadata, features, and graph structure should lead to richer, more specific context for the answer service.
*    **Separation of Concerns:** Distinct endpoints clearly separate different retrieval paradigms, making the system easier to understand, develop, and maintain.
*    **Future Adaptability:** New retrieval methods or data types can be added as additional endpoints without disrupting existing ones.