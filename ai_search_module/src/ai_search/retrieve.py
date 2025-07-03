import json
from dotenv import load_dotenv
from ai_search.fetch_configs import fetch_initial_config
from ai_search.retriever_logic import (
    fetch_service_specific_configs,
    multi_stage_retrieve
)
# Import the async singleton retriever getter
from ai_search.singleton import get_singleton_retriever
from ai_search.error_logger import Error, Info, Severity, log_error, log_info
from pydantic import BaseModel
from typing import List

load_dotenv()

class QueryItem(BaseModel):
    query: str
    bias: int

class QueryRequest(BaseModel):
    queries: List[QueryItem]
    productSpecialtyKey: str

class AiSearch:
    def __init__(self, service_account_info: dict, model_dir: str):
        """
        Initialize AiSearch with service account info and models directory path.
        :param service_account_info: GCP service account info as a dict
        :param model_dir: Path to the directory containing embedding models
        """
        self.service_account_info = service_account_info
        self.model_dir = model_dir
        # Singleton retriever will be fetched asynchronously when needed

    async def retrieve_chunks(self, request: QueryRequest) -> list[dict]:
        try:
            # parse product_specialty_key
            key_parts = request.productSpecialtyKey.split('/', 1)
            if len(key_parts) < 2:
                raise ValueError(f"Invalid productSpecialtyKey format: '{request.productSpecialtyKey}'. Expected 'bucket_name/directory_name'.")
            bucket_name, directory_name = key_parts

            # fetch initial config
            config_content_str = fetch_initial_config(
                bucket_name, directory_name, self.service_account_info
            )
            parsed_configs = json.loads(config_content_str)
            retriever_group = next(
                (group for group in parsed_configs["group"] if group["name"] == "retriever"),
                None
            )
            if retriever_group is None:
                raise ValueError("No 'retriever' group found in configuration")

            # service-specific configs
            collection_name, embedding_model, top_k = fetch_service_specific_configs(
                service_specific_configs=retriever_group["configs"],
                bucket_name=bucket_name,
                directory_name=directory_name,
                config_names=["Vector Store", "embedding model", "top k"],
                service_account_info=self.service_account_info
            )

            # get retriever using singleton client (async)
            weaviate_retriever = await get_singleton_retriever()
            retriever = weaviate_retriever.get_retriever(
                top_k=int(top_k),
                embedding_model=embedding_model,
                collection_name=collection_name,
                model_dir=self.model_dir
            )

            # retrieve
            results_data = await multi_stage_retrieve(request.queries, retriever)
            output = [{"query": q, "nodes": nodes} for q, nodes in results_data]

            return output

        except Exception as e:
            log_error(
                Error(
                    module="ai_search.retrieve_chunks",
                    code=102,
                    description=f"Retrieval error: {str(e)}",
                    exception=e
                ),
                Severity.ERROR
            )
            raise