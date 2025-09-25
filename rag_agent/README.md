## RAG Orchestrator Flow (serve_graph.py Entry Point)

This document describes the end‑to‑end execution flow of the `rag_agent` service. The main entry point is `serve_graph.py`. Three internally developed packages are installed into this environment:

- `ai_search` – Provides a singleton retriever abstraction over the vector database (Weaviate) and related embedding infra.
- `ai_answer` – Provides higher‑level LLM answering utilities (`answer_question`) with streaming + optional JSON schema validation.

`shared_kernel` is a shared support library (config fetchers, logging, singleton stores, model management, utilities, etc.).

---
### 1. Startup Lifecycle (FastAPI lifespan)
File: `serve_graph.py`

1. Load environment variables via `dotenv`.
2. Initialize Langfuse client & streaming callback handler (`langfuse_handler`).
3. Read `secrets/startup_configs.json` once into global `startup_configs`.
4. Call `initialize_configs(...)` (from `shared_kernel.fetch_configs`) – primes in‑memory caches / remote config layer.
5. Build per‑specialty LangGraph graphs by calling `build_graphs(trace, startup_configs)`.
   - Produces one compiled `StateGraph` per specialty (keyed by bucket/directory string) and stores each in `singleton_subdomain_graphs`.
6. Warm the `ai_search` retriever singleton (`get_singleton_retriever`).
7. Log successful initialization.

On shutdown (lifespan exit):
* Retrieves the singleton retriever and closes its underlying Weaviate client.

---
### 2. HTTP Surface

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/query` | POST | Execute a graph run for a user query (streamed SSE style JSON events). |
| `/health` | GET | Basic service liveness. |
| `/health/weaviate` | GET | Checks vector DB client connectivity. |
| `/health/sample-condition` | GET | Executes a lightweight streaming probe against a specific specialty graph. |
| `/health/litellm` | GET | Probes LiteLLM aggregator endpoints (health, liveness, readiness). |
| `/health/langfuse` | GET | Probes Langfuse public health & readiness endpoints. |
| `/test_retriever` | POST | Performance experiment: fire N async retrievals within ~1 second against Weaviate using local embedding + vector store stack. |

All sensitive endpoints require header `x-api-key` validated by `verify_api_key` (env: `RAG_API_KEY`).

---
### 3. Request Model (User Input)
Defined in `graph_handler.py`:

```python
class askquery(BaseModel):
    productSpecialtyKey: str            # maps to startup_configs value "bucket/directory"
    queries: list[querycontent]         # last element’s question is executed
    followups_enabled: Optional[bool]
    chatTitle_enabled: Optional[bool]
    additionalActions: Optional[list[actionItem]]
```

The server takes the **last** query object (`queries[-1].question`) as the active question.

Conversational Memory (Updated):
- The full list `queries` (each item contains historical `question` + its `answer` if already answered) is passed into the graph state as `all_queries_answers`.
- The **last** item is always treated as the active question; its (typically empty) `answer` is ignored for history construction.
- A `conversation_history` list (prior answered turns, in chronological order) is now forwarded to **three** LLM-invoking nodes:
  1. `hypothetical_document_embeddings` (HYDE synthetic document generation)
  2. `query_enrichment` (enriched / reformulated query generation)
  3. `answer_service` (final answer generation)
- HYDE & Query Enrichment still perform retrieval only on the active question (no multi-turn retrieval expansion yet); history is supplied purely as additional semantic grounding for better synthetic / enriched text generation.
- Retrieval itself (`normal_query` and subsequent vector searches) continues to operate single‑turn for performance predictability.
- No truncation / summarization is currently applied; all prior Q/A pairs (excluding the active turn) are passed verbatim. Future enhancements may add token budgeting.

---
### 4. Graph Retrieval Flow (High Level)

When `/query` is invoked:
1. Generate (or accept) a Langfuse / OTEL trace ID.
2. Resolve the `productSpecialtyKey` to bucket + directory from `startup_configs`.
3. Select the corresponding compiled graph from `singleton_subdomain_graphs`.
4. Call `get_graph_result(...)` which:
   - Wraps execution in a Langfuse span (trace instrumentation).
   - Builds initial graph state containing a `messages` list with a single `message_item(type="user_input", content={...})` including:
     - `query`
     - `productSpecialtyKey` tuple `(bucket, directory)`
     - `request_configs` (followups, chatTitle, additionalActions flags)
   - Streams LangGraph events (`stream_mode=["updates","custom"]`).
   - Converts internal node emissions into SSE‑like events (`event: <name>\n data: {...}\n\n`).
5. The FastAPI endpoint returns a `StreamingResponse`, letting the client progressively consume JSON event payloads.

---
### 5. LangGraph Composition
Defined in `query_enrichment_hyde_rag/graph_builder.py`:

Dynamic enablement (per specialty) for:
* HYDE generation node (`hypothetical_document_embeddings`) – gated by config `"hyde enabled"`.
* Query enrichment node (`query_enrichment`) – gated by config `"query enrichment enabled"`.

Always present core path:
```
START --> normal_query --> combiner --> rerank_chunks --> answer_service --> answer_extra --> END
```

Optional fan‑in branches (if enabled) also feed into `combiner`:
```
START --> hypothetical_document_embeddings --> combiner
START --> query_enrichment               --> combiner
```

Result: multiple parallel retrieval strategies whose contexts are merged.

---
### 6. Node Responsibilities

| Node | File | Purpose | Key Outputs / Stream Events |
|------|------|---------|------------------------------|
| `normal_query` | `normal_query_node.py` | Direct retrieval against vector store using raw user question. | Adds context nodes to state. |
| `hypothetical_document_embeddings` | `hyde_node.py` | HYDE: LLM creates a hypothetical expansion; that synthetic text is retrieved against. Now receives `conversation_history` for better grounding (history not directly concatenated into prompt—passed structurally). | Streams `hyde_chunk`, `hyde_chunk_end`; adds context nodes. |
| `query_enrichment` | `query_enrichment_node.py` | LLM reformulates/enriches the query for broader recall. Also receives `conversation_history` for semantically richer reformulations. | Streams `qe_chunk`, `qe_chunk_end`; adds context nodes. |
| `combiner` | `combiner_node.py` | Merges all accumulated `context_nodes` into formatted chunk strings with slug headers. | Emits `all_chunks` message. |
| `rerank_chunks` | `rerank_chunks_node.py` | Cross‑encoder reranks combined chunks for precision. | Adds `reranked_chunks`; `graph_handler` emits `retrieved_chunks` (from update events). |
| `answer_service` | `answer_node.py` | Prompt assembly (with or without context) + streaming LLM answer. | Streams `answer_chunk` events (concatenated into final answer). |
| `answer_extra` | `answer_extra_node.py` | Parallel post‑answer augmentations (followups, chat title, additional actions). | Streams `followups`, `chat_title`, `additional_actions`. |

State structure is typed in `shared_types.py` – notable additive list semantics via `Annotated[..., add]` allow accumulation across branches.

---
### 7. Retrieval Mechanics

Each retrieval node (_normal, HYDE, QE_) delegates to `common_retriever.call_retriever` with a normalized parameter bundle derived from service‑specific configs:

Config names used (examples):
- `user query retriever params`
- `hyde retriever params`
- `query enrichment retriever params`

Each param block yields required fields: `max context words`, `top k`, `embedding model`, `collection name`.

`ai_search` singleton internally owns a Weaviate async client + embedding logic. Retrieved objects become `context_nodes` with metadata (e.g. `section_slug`).

---
### 8. Reranking

`rerank_chunks_node` loads a cross encoder model `cross-encoder-ms-marco-MiniLM-L-6-v2` exactly once using an async double‑checked lock via `shared_kernel.model_manager.encoder_manager` for thread safety. Top‑K (default 3) chunks are selected for answer generation.

---
### 9. Answer Generation

`answer_service` (and Upstream HYDE / Query Enrichment history usage):
1. Selects appropriate final step prompt template (with or without context) from config.
2. Embeds chunks inline with explicit slugs.
3. Streams LLM output token fragments (`answer_chunk`).
4. Aggregates and returns final `answer_response` message for downstream enrichment.
 5. (Conversational memory) If `all_queries_answers` length > 1, prior Q/A pairs (excluding the last unanswered turn) are transformed into a `conversation_history` list (same schema now also supplied earlier to HYDE & Query Enrichment). In `ai_answer`, they expand into chat messages in order: System Prompt → Q1 → A1 → … → Qn → Active Question.

Notes:
- No summarization or truncation logic is applied yet; future enhancement may add token budgeting & max-history config.
- A configuration flag to toggle inclusion of history can be introduced easily (currently always included when present).

---
### 10. Post‑Answer Augmentations

`answer_extra_node.answer_supplement` launches up to three concurrent async tasks (conditional):
- `followup` – JSON list of suggested next questions.
- `chat_title` – Concise summary title.
- `additionalActions` – Action suggestions filtered from configured list.

Each result is streamed immediately upon completion to minimize perceived latency.

---
### 11. Streaming Protocol (Server → Client)

`get_graph_result` converts graph emissions into Server‑Sent Event style frames:

```
event: <event_name>
data: { JSON payload }

```

Possible `event` values: `hyde_chunk`, `hyde_chunk_end`, `qe_chunk`, `qe_chunk_end`, `retrieved_chunks`, `answer_chunk`, `followups`, `chat_title`, `additional_actions`.

Client assembles incremental fields; final answer not explicitly terminated with a special event—completion inferred when stream closes.

---
### 12. Health Probes

| Probe | Behavior |
|-------|----------|
| `/health/weaviate` | Confirms client object exists & `is_connected()`. |
| `/health/sample-condition` | Executes small graph run (`"health check"` query) with 7s timeout; inspects first streamed event (must not be `error`). |
| `/health/litellm` | Three endpoints: `/health`, `/health/liveness`, `/health/readiness`; aggregates pass/fail. |
| `/health/langfuse` | Checks Langfuse public `/api/public/health` + `/api/public/ready`. |

Failures logged with structured error codes (52xx / 53xx series, etc.).

---
### 13. Logging & Tracing

Central logging utilities from `shared_kernel.error_logger`:
- `log_info`, `log_error`, `log_debug` emitting structured payloads with module, code, severity.
- Each graph run carries a `trace` dict injected into state & forwarded to nodes (some nodes create fallback traces if absent).

Langfuse instrumentation:
- A span wraps full graph run: name `rag_graph_execution`.
- Input & summarized output metadata added via `span.update_trace`.

Trace Propagation Contract:
- Every inbound /query request must supply (or the server must create exactly once) a `trace` dict: `{ "id": "<stable-correlation-id>", "function": "graph_run" }`.
- Internal nodes NEVER mint new UUIDs; they re-use the provided trace.
- Utility `ensure_trace(trace, function_name)` (in `shared_kernel.trace_utils`) normalizes traces and emits WARN codes if something is off:
  - 9101 – Missing trace object (None/Falsey); dummy `{id: "missing-trace"}` injected.
  - 9102 – Malformed trace lacking `id`; dummy id injected.
- The `function` field may be updated locally for clearer logs (node name) without changing `id`.
- Any WARN here indicates an upstream propagation gap to fix; production should ideally see zero 9101/9102 occurrences.

Example (node usage):
```python
from shared_kernel import ensure_trace
trace = ensure_trace(state.get("trace"), "normal_query")
log_debug(trace, Debug(module="normal_query", message="..."))
```

---
### 14. Configuration Resolution

`startup_configs.json` maps external product specialty keys to `bucket/directory` pairs. During execution, per‑node parameterization queries GCP (or remote) config service via `fetch_service_specific_configs` for named config entries. The enabling / disabling of optional branches (HYDE, query enrichment; plus followups/chat title/additional actions) is entirely data‑driven.

---
### 15. Error Handling Strategy

Patterns:
- Validate preconditions early (e.g., message types, presence of user input).
- Wrap high‑level orchestration (`get_graph_result`) in try/except to log and re‑raise.
- Node‑level exceptions are logged with unique error codes (1001–1042 range across nodes) for observability.
- `/query` endpoint catches any exception and returns `500 {"error": "Internal server error"}` after logging.

---
### 16. Performance Notes

- Parallel enrichment branches (HYDE / Query Enrichment) run concurrently from `START` to reduce wall time.
- Additional post‑answer tasks run concurrently.
- Cross‑encoder model loaded once and cached.
- Weaviate client persisted via singleton; closed only at shutdown.
- `/test_retriever` endpoint provides micro‑benchmarking (dispatches N evenly spaced async retrieval calls within ~1s; reports per‑call elapsed times plus cumulative wall time).

---
### 17. Extending the Graph

To add a new optional retrieval augmentation:
1. Implement new node function returning partial state with `context_nodes`.
2. Add conditional enablement flag in configs (e.g., `"new feature enabled"`).
3. Modify `enabled_node_transformations` to append the node key when enabled.
4. Add node + edges in `build_graphs` mirroring existing pattern.
5. Emit custom streaming events (if needed) via `get_stream_writer()` inside the node.

---
### 18. Data Flow Summary (Visual)

```
User HTTP Request (/query)
  -> verify_api_key
  -> locate compiled graph
  -> get_graph_result
        State(messages=[user_input])
        |\
        | \-- normal_query (retrieval)
        | \-- hypothetical_document_embeddings (HYDE, optional) --+
        | \-- query_enrichment (optional) -----------------------+
        +--> combiner (merge context)
             -> rerank_chunks (cross encoder)
             -> answer_service (LLM answer stream)
             -> answer_extra (followups / chat title / actions)
  -> StreamingResponse (SSE events)
```

---
### 19. Key Globals / Singletons

- `startup_configs` – in‑memory map of specialty -> bucket/directory.
- `singleton_subdomain_graphs` – map of bucket/directory -> compiled LangGraph.
- `ai_search` retriever singleton – abstracts vector DB and embedding.
- `_model` (cross encoder) – cached reranker model.

---
### 20. Event Glossary

| Event | Meaning |
|-------|---------|
| `hyde_chunk` / `hyde_chunk_end` | Streaming synthetic HYDE query generation. |
| `qe_chunk` / `qe_chunk_end` | Streaming enriched query generation. |
| `retrieved_chunks` | Emitted when reranked chunk list becomes available. |
| `answer_chunk` | Incremental answer token/content segment. |
| `followups` | List of suggested follow‑up questions. |
| `chat_title` | Generated conversation title. |
| `additional_actions` | Suggested additional action names. |

---
### 21. Security Considerations

- API key gate on `/query` (and any other future write endpoints should reuse `verify_api_key`).
- Secrets (service accounts, startup configs) reside in `secrets/` – ensure proper deployment‑time secret management (not baked into image where possible).
- Config‑driven model & retriever parameters reduce need for code redeploy to tune behavior.

---
### 22. Observability Recommendations (Future)

- Add explicit completion / error final event for `/query` stream to simplify client logic.
- Expand span metadata with retrieval timing breakdown per node.
- Introduce circuit breaker metrics for external dependencies (Weaviate, LiteLLM, Langfuse).

---
### 23. Quick Reference – Control Flags (Config Names)

| Capability | Config Name | Consumed By |
|------------|-------------|-------------|
| HYDE branch | `hyde enabled` | `enabled_node_transformations` |
| Query enrichment branch | `query enrichment enabled` | `enabled_node_transformations` |
| Followups | `followup enabled` | `answer_extra_node` |
| Chat title | `chat title enabled` | `answer_extra_node` |
| Additional actions | `additional actions` | `answer_extra_node` |

Request overrides (precedence) come from `request_configs` inside initial `user_input` message.

---
### 24. Minimal Example Flow

1. Client POSTs `/query` with:
```json
{
  "productSpecialtyKey": "tes/sample-condition",
  "queries": [{"question": "What are symptoms?"}],
  "followups_enabled": true,
  "chatTitle_enabled": true
}
```
2. Server resolves config -> builds state -> executes graph.
3. Client receives a stream: `hyde_chunk` (if enabled), `qe_chunk` (if enabled), `retrieved_chunks`, multiple `answer_chunk`, then `followups`, `chat_title`, `additional_actions` (as applicable) before stream ends.

Multi‑Turn Example (Two Turns):
```json
{
  "productSpecialtyKey": "tes/sample-condition",
  "queries": [
    {"question": "What are common symptoms?", "answer": "(previous model answer text)"},
    {"question": "How are they treated?", "answer": ""}
  ]
}
```
- Retrieval, HYDE, and enrichment operate only on "How are they treated?".
- The first Q/A pair is injected into `conversation_history` for answer generation context.

Planned (Not Yet Implemented):
- Summarization / token budgeting for long histories (current behavior forwards full prior turns verbatim).
- Retrieval fusion or multi‑turn retrieval variants leveraging earlier answers.
- History‑aware reranking heuristics.

---
### 25. Maintaining This Document

Update when:
- New node added or edge changed.
- New health endpoint introduced.
- Event types expanded.
- Config key naming conventions updated.

---
End of architecture overview.
