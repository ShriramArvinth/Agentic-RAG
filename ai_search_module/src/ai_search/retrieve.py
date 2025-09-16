from dotenv import load_dotenv
from ai_search.retriever_logic import multi_stage_retrieve
from ai_search.singleton import get_singleton_retriever
from pathlib import Path
from pydantic import BaseModel
from typing import List
from shared_kernel.error_logger import Error, Severity, log_error
from shared_kernel import ensure_trace
from openinference.instrumentation.llama_index import LlamaIndexInstrumentor
from langfuse import get_client
from shared_kernel.fetch_configs import initialize_configs
import json

load_dotenv()

# NOTE: This module previously created a random trace at import time. That broke
# trace correlation for callers. Initialization now relies on caller-provided
# startup routines. We keep config initialization ONLY if configs not yet loaded.
try:
    config_path = Path(__file__).parent.parent.parent / "secrets" / "startup_configs.json"
    with open(config_path, "r") as f:
        startup_configs = json.load(f)
    # Use a deterministic dummy trace for startup config initialization; real
    # requests must supply their own trace later.
    initialize_configs({"id": "startup", "function": "ai_search.startup"}, startup_configs)
except Exception:
    # Silently ignore; upstream service may already have initialized configs.
    pass

LlamaIndexInstrumentor().instrument()
langfuse = get_client()

class QueryItem(BaseModel):
    query: str
    max_context_words: int
    top_k: int
    collection_name: str
    embedding_model: str

class QueryRequest(BaseModel):
    queries: List[QueryItem]
    productSpecialtyKey: str

class AiSearch:
    def __init__(self, model_dir: str):
        """
        Initialize AiSearch with service account info and models directory path.
        :param service_account_info: GCP service account info as a dict
        :param model_dir: Path to the directory containing embedding models
        """
        self.model_dir = model_dir

    async def retrieve_chunks(self, request: QueryRequest, trace: dict) -> list[dict]:
        try:
            trace = ensure_trace(trace, "AiSearch.retrieve_chunks")
            llamaindex_trace_id = langfuse.create_trace_id(seed=trace["id"])
            with langfuse.start_as_current_span(
                name="AiSearch.retrieve_chunks",
                trace_context={
                    "trace_id": llamaindex_trace_id
                }
            ) as span:

                span.update(input=request.model_dump_json())

                # parse product_specialty_key if any package specific config is needed
                key_parts = request.productSpecialtyKey.split('/', 1)
                if len(key_parts) < 2:
                    raise ValueError(f"Invalid productSpecialtyKey format: '{request.productSpecialtyKey}'. Expected 'bucket_name/directory_name'.")
                bucket_name, directory_name = key_parts

                # get weaviate retriever instance (singleton client)
                weaviate_retriever = await get_singleton_retriever()

                # retrieve with each query having its own retriever
                results_data = await multi_stage_retrieve(request.queries, weaviate_retriever, self.model_dir, trace)
                output = [{"query": q, "nodes": nodes} for q, nodes in results_data]

                span.update(output=output)
                return output
            langfuse.flush()

        except Exception as e:
            trace = ensure_trace(trace if isinstance(trace, dict) else None, "AiSearch.retrieve_chunks")
            log_error(
                trace,
                Error(
                    module="ai_search.retrieve_chunks",
                    code=102,
                    description=f"Retrieval error: {str(e)}",
                    exception=e,
                ),
                Severity.ERROR,
            )
            raise