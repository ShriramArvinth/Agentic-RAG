from dotenv import load_dotenv
from ai_search.retriever_logic import (
    multi_stage_retrieve
)
# Import the async singleton retriever getter
from ai_search.singleton import get_singleton_retriever
from pathlib import Path
from pydantic import BaseModel
from typing import List
from shared_kernel.error_logger import Error, Severity, log_error, create_default_trace

# un-comment when testing
# from shared_kernel.fetch_configs import initialize_configs
# import uuid
# import json
# load_dotenv()
# trace = {"id": str(uuid.uuid4()), "function": "lifespan_startup"}
# config_path = Path(__file__).parent.parent.parent / "secrets" / "startup_configs.json"
# with open(config_path, "r") as f:
#     startup_configs = json.load(f)
# initialize_configs(trace, startup_configs)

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

    async def retrieve_chunks(self, request: QueryRequest, trace=None) -> list[dict]:
        try:
            if trace is None:
                trace = create_default_trace()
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

            return output

        except Exception as e:
            if trace is None:
                trace = create_default_trace()
            log_error(trace,
                Error(
                    module="ai_search.retrieve_chunks",
                    code=102,
                    description=f"Retrieval error: {str(e)}",
                    exception=e
                ),
                Severity.ERROR
            )
            raise