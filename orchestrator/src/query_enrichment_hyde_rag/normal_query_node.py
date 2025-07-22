from .shared_types import State
from .utils import log_start, log_end
from shared_kernel.fetch_configs import fetch_service_specific_configs
from src.error_logger import log_error, Severity, Error
from .common_retriever import call_retriever

def normal_query(state: State) -> State:
    log_start("normal_query", "Prepare user query for retrieval")
    try:
        assert state["messages"][-1].type == "user_input", \
            f"Expected user_input but got {state['messages'][-1].type}"
        query = state["messages"][-1].content["query"]

        result = {
            "NQContextGetterInput": {
                "input_string": query
            }
        }
        log_end("normal_query", "Successfully prepared query for retrieval")
        return result

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1007,
            description=f"An error occurred during query retrieval: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e

async def normal_query_retriever(state: State) -> State:
    log_start("normal_query_retriever", "Execute retrieval for normal query")
    
    bucket, directory = state["messages"][-1].content["productSpecialtyKey"]
    
    user_query_retriever_params = fetch_service_specific_configs(
        module_name="orchestrator",
        bucket_name=bucket,
        directory_name=directory,
        config_names=["user query retriever params"] 
    )[0]
    
    required_params = {
        "max context words": None,
        "top k": None,
        "embedding model": None,
        "collection name": None,
    }

    for item in user_query_retriever_params:
        name = item["name"]
        if name in required_params:
            if name in ["max context words", "top k"]:
                required_params[name] = int(item["value"])
            else:
                required_params[name] = item["value"]

    missing = [name for name, value in required_params.items() if value is None]
    if missing:
        raise ValueError(f"Required parameter(s) {', '.join(missing)} not found in user query retriever params")

    retriever_input = {
        "input_string": state["NQContextGetterInput"]["input_string"],
        "max_context_words": required_params["max context words"],
        "collection_name": required_params["collection name"],
        "embedding_model": required_params["embedding model"],
        "top_k": required_params["top k"],
        "productSpecialtyKey": f"{bucket}/{directory}"
    }
    
    context_nodes = (await call_retriever(retriever_input)).get("context_nodes")
    log_end("normal_query_retriever", "Successfully executed retrieval for normal query")
    return {
        "context_nodes": context_nodes
    }