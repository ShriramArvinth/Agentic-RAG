from .shared_types import State, message_item
from src.error_logger import log_error, Severity, Error


def combine_hyde_and_enriched_query(state: State):
    try:
        hyde_query = None
        enriched_query = None
        
        # Extract both modifications from retriever_results
        for result in state.get("retriever_results", []):
            if result.type == "hyde_response":
                hyde_query = result.content.get("hyde_query")
            elif result.type == "query_enrichment_response":
                enriched_query = result.content.get("enriched_query")
        
        # Check if have both query types are missing (because the previous super step can continue without an 
        # error even if one modification is successful)
        if not hyde_query and not enriched_query:
            raise ValueError(f"Neither HYDE nor enriched query found in state. Retriever results found: {state.get('retriever_results', [])}")
        
        # If one is missing, use the other one
        if not hyde_query:
            combined_query = enriched_query
            source = "enriched_query_only"
        elif not enriched_query:
            combined_query = hyde_query
            source = "hyde_query_only"
        else:
            combined_query = f"{hyde_query} \n\n {enriched_query}"
            source = "combined"
        
        return {
            "messages": [
                message_item(
                    type="hyde_and_query_enrichment_response",
                    content={
                        "combined_query": combined_query,
                        "source": source,
                        "hyde_query": hyde_query,
                        "enriched_query": enriched_query
                    }
                )
            ]
        }
    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1003,
            description=f"An error occurred during combining HYDE and enriched queries: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e
