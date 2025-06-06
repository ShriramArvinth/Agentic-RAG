from langgraph.graph import StateGraph, START, END
from langgraph.graph.state import CompiledStateGraph

from .shared_types import State
from .hyde_node import hypothetical_document_embeddings
from .query_enrichment_node import query_enrichment
from .retriever_node import retriever_service
from .answer_node import answer_service
from .followup_node import followup_service


def build_query_enrichment_hyde_rag_graph() -> CompiledStateGraph:
    """Builds and compiles the query enrichment HYDE RAG graph."""
    graph_builder = StateGraph(State)
    
    # Add nodes
    graph_builder.add_node("hypothetical_document_embeddings", hypothetical_document_embeddings)
    graph_builder.add_node("query_enrichment", query_enrichment)
    graph_builder.add_node("retriever_service", retriever_service)
    graph_builder.add_node("answer_service", answer_service)
    graph_builder.add_node("followup_service", followup_service)

    # Add edges - Retriever service runs after both HYDE and query enrichment complete
    graph_builder.add_edge(START, "hypothetical_document_embeddings")
    graph_builder.add_edge(START, "query_enrichment")
    graph_builder.add_edge("hypothetical_document_embeddings", "retriever_service")
    graph_builder.add_edge("query_enrichment", "retriever_service")
    graph_builder.add_edge("retriever_service", "answer_service")
    graph_builder.add_edge("answer_service", "followup_service")
    graph_builder.add_edge("followup_service", END)

    compiled_graph_obj = graph_builder.compile()
    print("Query enrichment HYDE RAG graph compiled successfully.")
    return compiled_graph_obj
