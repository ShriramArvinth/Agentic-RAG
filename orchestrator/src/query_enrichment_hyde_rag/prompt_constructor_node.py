from .shared_types import State, message_item
from src.error_logger import log_error, Severity, Error
from src.prompt_builder import construct_prompt_dict


def prompt_constructor_service(state: State):
    try:
        assert state["messages"][-1].type == "retriever_response", (
            f"Expected type is retriever_response, but received {state['messages'][-1].type}."
        )

        chunks = state["messages"][-1].content["chunks"]
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        if not user_input_message:
            raise ValueError("User input query not found in state.")
        question = user_input_message.content["query"]

        prompt_dict = construct_prompt_dict(question, chunks)

        return {
            "messages": [
                message_item(
                    type="prompt_constructed",
                    content={
                        "prompt_dict": prompt_dict, 
                    }
                )
            ]
        }

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1007,
            description=f"An error occurred during prompt construction: {str(e)}",
            excpetion=e
        ), Severity.ERROR)
        raise e
