from langgraph.graph import StateGraph, START, END

from .shared_types import State
from .normal_query_node import normal_query
from .query_enrichment_node import query_enrichment
from .hyde_node import hypothetical_document_embeddings
from .combiner_node import combiner
from .rerank_chunks_node import rerank_chunks_node
from .answer_node import answer_service
from .answer_extra_node import answer_supplement 
from shared_kernel.fetch_configs import fetch_service_specific_configs
from shared_kernel.singleton_store import singleton_subdomain_graphs
from shared_kernel.error_logger import log_error, log_info, Error, Info, Severity

def enabled_node_transformations(trace: dict, bucket_name, directory_name):
    hyde_enabled, qe_enabled = fetch_service_specific_configs(
        trace=trace,
        module_name="orchestrator",
        bucket_name=bucket_name,
        directory_name=directory_name,
        config_names=["hyde enabled", "query enrichment enabled"] 
    )
    enabled_nodes = []
    if hyde_enabled:
        enabled_nodes.append("hypothetical_document_embeddings")
    if qe_enabled:
        enabled_nodes.append("query_enrichment")
    return enabled_nodes

def build_graphs(trace: dict, startup_configs):
    """
    Build graphs for each config in the provided startup_configs dict.
    :param trace: Trace dictionary for logging
    :param startup_configs: dict mapping config keys to 'bucket_name/directory_name' strings
    """
    if trace is None:
        raise ValueError("trace is required for build_graphs but was None")

    for key, value in startup_configs.items():
        # value is expected to be 'bucket_name/directory_name'
        try:
            bucket_name, directory_name = value.split("/", 1)
        except Exception as e:
            log_error(
                trace,
                Error(
                    module="orchestrator",
                    code=1001,
                    description=f"Skipping config {key} due to invalid value: {value}",
                    exception=e
                ),
                Severity.ERROR
            )
            continue

        try:
            enabled = enabled_node_transformations(trace, bucket_name, directory_name)

            graph_builder = StateGraph(State)
            graph_builder.add_node("normal_query", normal_query)

            if "hypothetical_document_embeddings" in enabled:
                graph_builder.add_node("hypothetical_document_embeddings", hypothetical_document_embeddings)
            if "query_enrichment" in enabled:
                graph_builder.add_node("query_enrichment", query_enrichment)

            graph_builder.add_node("combiner", combiner)
            graph_builder.add_node("rerank_chunks", rerank_chunks_node)
            graph_builder.add_node("answer_service", answer_service)
            graph_builder.add_node("answer_extra", answer_supplement)

            graph_builder.add_edge(START, "normal_query")
            graph_builder.add_edge("normal_query", "combiner")

            if "hypothetical_document_embeddings" in enabled:
                graph_builder.add_edge(START, "hypothetical_document_embeddings")
                graph_builder.add_edge("hypothetical_document_embeddings", "combiner")
            if "query_enrichment" in enabled:
                graph_builder.add_edge(START, "query_enrichment")
                graph_builder.add_edge("query_enrichment", "combiner")

            graph_builder.add_edge("combiner", "rerank_chunks")
            graph_builder.add_edge("rerank_chunks", "answer_service")
            graph_builder.add_edge("answer_service", "answer_extra")
            graph_builder.add_edge("answer_extra", END)

            compiled_graph_obj = graph_builder.compile()
            singleton_subdomain_graphs[value] = compiled_graph_obj
            log_info(
                trace,
                Info(
                    module="orchestrator",
                    message=f"Query enrichment HYDE RAG graph compiled and stored for config: {value}"
                )
            )
        except Exception as e:
            log_error(
                trace,
                Error(
                    module="orchestrator",
                    code=1002,
                    description=f"Failed to build graph for config: {value}",
                    exception=e
                ),
                Severity.ERROR
            )
            # proceed to next config without raising
            continue

    log_info(
        trace,
        Info(
            module="orchestrator",
            message="All graphs compiled and stored in singleton_subdomain_graphs."
        )
    )
