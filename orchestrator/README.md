### Basic RAG

For creating the graph, all the specific nodes are defined inside `{rag type}_rag.py`. The messages between the states are defined in the following format:

First of all, some nodes are common to most RAG strategies. These are:
- Retriever (retrieves relevant context given the collection name, the user query and the embedding model.)
- Prompt Builder (builds the prompt for the final answer)
- Answer (synthesizes the final answer)

All messages are stored in a list. Each item in this list (message) would have the following structure:
- type
- content

This structure is flexible enough that any node can indicate its type and its content, and therefore any node in the graph can find out- "to which of the other nodes does a particular message in the messages list belong to" by reading the `type` field. And each node can define thier own output schema in the `content` field. Since each node has their own output schema, the next node (as per the control flow) is the only node that knows this schema- and we can avoid confusions by making the output schema unique for each node. 

For example, the starting node will always add this message into the messages list:
```
    type: "user_input"
    content: {
        "query": str
    }
```

The retriever node's output will always be in this format:
```
    type: "retriever_response" 
    content: {
        "chunks": list[str] 
    }
```

And finally, `serve_graph.py` will import the nodes from one of the files, define the graph and serve it.

### Query enrichment + HYDE RAG

Here, we run 2 nodes (query enrichment, hypoetical embeddings) nodes in parallel, and store their results in a separate key called `retriever_results` inside the global graph state. This new key will only serve the purpose of collecting the results from the retriever and pass it to the next node.

## Security Configuration

The orchestrator API endpoints are secured with API key authentication. All protected endpoints require an `x-api-key` header.

### Environment Variables

Set the following environment variable:
- `API_KEY`: The secret API key for authenticating requests

### Endpoints

- `POST /query` - Main query endpoint (requires authentication)
- `GET /health` - Health check endpoint (no authentication required)

### Authentication

Include the API key in your requests:
```bash
curl -X POST "http://localhost:8001/query" \
  -H "Content-Type: application/json" \
  -H "x-api-key: your_secret_api_key_here" \
  -d '{"queries": [{"question": "your question"}], "productSpecialtyKey": "key", "followups_enabled": true, "chatTitle_enabled": true, "additionalActions": []}'
```