
# RAG Agent Technical Documentation

This document details the technical implementation of the RAG Agent module, which orchestrates the entire RAG process using LangGraph.


### Basic RAG

The basic RAG flow is implemented using the `normal_query` and `normal_query_retriever` nodes (see `src/query_enrichment_hyde_rag/normal_query_node.py`). The graph is dynamically constructed in `src/query_enrichment_hyde_rag/graph_builder.py`.

**Node sequence:**
1. **normal_query**: Prepares the user query for retrieval.
2. **normal_query_retriever**: Retrieves relevant context chunks for the query.
3. **combiner**: Combines all retrieved context nodes into a single list of chunks.
4. **rerank_chunks**: (Optional) Reranks the retrieved chunks.
5. **answer_service**: Synthesizes the final answer.
6. **answer_extra**: (Optional) Adds any extra answer information.

All messages between nodes are stored in a list, each with a `type` and `content` field. Each node defines its own output schema in the `content` field, and only the next node in the control flow needs to know this schema.

Example message structure:
```
type: "user_input"
content: {
    "query": str
}
```

Retriever node output:
```
type: "retriever_response"
content: {
    "chunks": list[str]
}
```

The graph is served by `serve_graph.py`, which imports the nodes and defines the control flow.


### Query Enrichment + HYDE RAG

In this advanced RAG strategy, both the `query_enrichment` and `hypothetical_document_embeddings` (HYDE) nodes are run in parallel (see `src/query_enrichment_hyde_rag/query_enrichment_node.py` and `src/query_enrichment_hyde_rag/hyde_node.py`).

**Node sequence:**
1. **normal_query**: Prepares the user query for retrieval (always present).
2. **query_enrichment** (optional, config-driven): Enriches the user query using an LLM for better retrieval.
3. **hypothetical_document_embeddings** (optional, config-driven): Generates hypothetical documents using the HYDE technique.
4. **qe_retriever** and **hyde_retriever**: Retrieve context for the enriched and hypothetical queries, respectively.
5. **combiner**: Collects and merges results from all retrievers.
6. **rerank_chunks**: Reranks the combined chunks.
7. **answer_service**: Synthesizes the final answer.
8. **answer_extra**: (Optional) Adds any extra answer information.

The results from the parallel retrievers are stored in the graph state and passed to the next node for combination and answer synthesis. The exact nodes included depend on configuration, and the graph is built dynamically in `graph_builder.py`.

#### Endpoints

- `POST /query` - Main query endpoint (requires authentication)
- `GET /health` - Health check endpoint (no authentication required)

#### Sample API Request

Include the API key in your requests:
```bash
curl --location '{CLOUD_RUN_URL}/query' \
--header 'x-api-key: {API_KEY}' \
--header 'Content-Type: application/json' \
--data '{
  "productSpecialtyKey": "{PRODUCT_SPECIALTY_KEY}",
  "queries": [
    {
      "question": "{QUESTION}",
    }
  ]
}'
```