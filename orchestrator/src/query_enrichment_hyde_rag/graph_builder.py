from langgraph.graph import StateGraph, START, END
from langgraph.graph.state import CompiledStateGraph

from .shared_types import State
from .normal_query_node import normal_query, normal_query_retriever
from .query_enrichment_node import query_enrichment, qe_retriever
from .hyde_node import hypothetical_document_embeddings, hyde_retriever
from .node_combiner import combiner
from .rerank_chunks import rerank_chunks_node
from .answer_node import answer_service
from .answer_extra_node import answer_supplement 
from src.fetch_configs import fetch_initial_config
from shared_kernel.fetch_configs import fetch_service_specific_configs
import json

def enabled_node_configs():
    bucket_name, directory_name = "tes-configs", "wld"
    config_content_str = fetch_initial_config(bucket_name, directory_name)
    parsed_configs = config_content_str
    
    orchestrator_group = next(
        (group for group in parsed_configs["group"] if group["name"] == "orchestrator"),
        None
    )

    hyde_enabled, qe_enabled = fetch_service_specific_configs(
        service_specific_configs=orchestrator_group["configs"],
        bucket_name=bucket_name,
        directory_name=directory_name,
        config_names=["hyde enabled", "query enrichment enabled"] 
    )

    # only include the HYDE and Query Enrichment nodes if enabled
    enabled_nodes = []
    if hyde_enabled:
        enabled_nodes.append("hypothetical_document_embeddings")
    if qe_enabled:
        enabled_nodes.append("query_enrichment")
    return enabled_nodes

def build_query_enrichment_hyde_rag_graph() -> CompiledStateGraph:
    """Builds and compiles the query enrichment HYDE RAG graph."""
    graph_builder = StateGraph(State)
    graph_builder.add_node("normal_query", normal_query)
    graph_builder.add_node("normal_query_retriever", normal_query_retriever)

    enabled = enabled_node_configs()
    if "hypothetical_document_embeddings" in enabled:
        graph_builder.add_node("hypothetical_document_embeddings", hypothetical_document_embeddings)
        graph_builder.add_node("hyde_retriever", hyde_retriever)
    if "query_enrichment" in enabled:
        graph_builder.add_node("query_enrichment", query_enrichment)
        graph_builder.add_node("qe_retriever", qe_retriever)

    graph_builder.add_node("combiner", combiner)
    graph_builder.add_node("rerank_chunks", rerank_chunks_node)
    graph_builder.add_node("answer_service", answer_service)
    graph_builder.add_node("answer_extra", answer_supplement)


    graph_builder.add_edge(START, "normal_query")
    graph_builder.add_edge("normal_query", "normal_query_retriever")
    graph_builder.add_edge("normal_query_retriever", "combiner")

    # Add edges from START
    if "hypothetical_document_embeddings" in enabled:
        graph_builder.add_edge(START, "hypothetical_document_embeddings")
        graph_builder.add_edge("hypothetical_document_embeddings", "hyde_retriever")
        graph_builder.add_edge("hyde_retriever", "combiner")
    
    if "query_enrichment" in enabled:
        graph_builder.add_edge(START, "query_enrichment")
        graph_builder.add_edge("query_enrichment", "qe_retriever")
        graph_builder.add_edge("qe_retriever", "combiner")


    graph_builder.add_edge("combiner", "rerank_chunks")
    graph_builder.add_edge("rerank_chunks", "answer_service")
    graph_builder.add_edge("answer_service", "answer_extra")
    graph_builder.add_edge("answer_extra", END)

    compiled_graph_obj = graph_builder.compile()
    print("Query enrichment HYDE RAG graph compiled successfully.")
    return compiled_graph_obj
