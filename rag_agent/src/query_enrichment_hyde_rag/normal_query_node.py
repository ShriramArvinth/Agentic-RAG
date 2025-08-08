from .shared_types import State
from shared_kernel.utils import execution_time_info
from shared_kernel.error_logger import log_info, Info, log_error, Severity, Error, log_debug, Debug
from shared_kernel.fetch_configs import fetch_service_specific_configs
from .common_retriever import call_retriever

async def normal_query(state: State) -> State:
    # trace = state.get("trace", {"id": "unknown", "function": "normal_query"})
    trace = {"id": "unknown", "function": "normal_query"}
    
    log_debug(trace, Debug(
        module="normal_query",
        message=execution_time_info(
            function_name="normal_query",
            description="Prepare user query for retrieval",
            status="START"
        )
    ))
    try:
        assert state["messages"][-1].type == "user_input", \
            f"Expected user_input but got {state['messages'][-1].type}"
        query = state["messages"][-1].content["query"]

        log_debug(trace, Debug(
            module="normal_query",
            message=execution_time_info(
                function_name="normal_query",
                description="Successfully prepared user query for retrieval",
                status="END"
            )
        ))
        
        # Build retriever context with only required fields for retrieval
        retriever_context = {
            "messages": [state["messages"][-1]],  # Only the last message with productSpecialtyKey
            "NQContextGetterInput": {
                "input_string": query
            },
            "trace": state.get("trace", {"id": "unknown", "function": "normal_query"})
        }
        
        # Get context nodes using private retriever function
        context_nodes = await _normal_query_retriever(retriever_context)
        
        result = {
            "NQContextGetterInput": {
                "input_string": query
            },
            "context_nodes": context_nodes
        }
        return result

    except Exception as e:
        log_error(trace, Error(
            module="query_enrichment_hyde_rag",
            code=1007,
            description=f"An error occurred during query retrieval: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e

async def _normal_query_retriever(state: State):
    trace = state.get("trace", {"id": "unknown", "function": "_normal_query_retriever"})
    
    log_debug(trace, Debug(
        module="normal_query_retriever",
        message=execution_time_info(
            function_name="_normal_query_retriever",
            description="Execute retrieval for normal query",
            status="START"
        )
    ))
    
    bucket, directory = state["messages"][-1].content["productSpecialtyKey"]
    
    user_query_retriever_params = fetch_service_specific_configs(
        trace=trace,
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
    log_debug(trace, Debug(
        module="normal_query_retriever",
        message=execution_time_info(
            function_name="_normal_query_retriever",
            description="Successfully executed retrieval for normal query",
            status="END"
        )
    ))
    return context_nodes