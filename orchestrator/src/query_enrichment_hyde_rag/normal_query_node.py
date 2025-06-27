from .shared_types import State
from .utils import fetch_service_specific_configs
from src.error_logger import log_error, Severity, Error
from .common_retriever import call_retriever

def normal_query(state: State) -> State:
    """
    Prepares the user query for retrieval by fetching the user query bias.
    """
    try:
        assert state["messages"][-1].type == "user_input", \
            f"Expected user_input but got {state['messages'][-1].type}"
        query = state["messages"][-1].content["query"]
        bucket, directory = state["messages"][-1].content["productSpecialtyKey"]
        configs_json = state["messages"][-1].content["config"]
        orchestrator_group = next(
            (group for group in configs_json["group"] if group["name"] == "orchestrator"),
            None
        )

        # Fetch the bias for the initial user query
        user_query_bias, = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
            bucket_name=bucket,
            directory_name=directory,
            config_names=["user query bias"]
        )

        return {
            "NQContextGetterInput": {
                "input_string": query,
                "prune_bias": int(user_query_bias),
                "productSpecialtyKey": f"{bucket}/{directory}",
                "vector_store": state["messages"][-1].content["vector_store"]
            }
        }

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1007,
            description=f"An error occurred during query retrieval: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e

async def normal_query_retriever(state: State) -> State:
    context_nodes = (await call_retriever(state["NQContextGetterInput"])).get("context_nodes")
    return {
        "context_nodes": context_nodes
    }