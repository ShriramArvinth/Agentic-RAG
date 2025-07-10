from typing import Iterator
from .shared_types import State, message_item
from .utils import fetch_service_specific_configs
from src.error_logger import log_error, Severity, Error
from langchain.prompts import PromptTemplate
from model_gateway.answer import QuestionRequest, AnswerResponse, answer_question
from langgraph.config import get_stream_writer
from datetime import datetime
def answer_service(state: State):
    now = datetime.now()
    print(f"[answer_service START] Minute: {now.minute}, Second: {now.second}")
    try:
        # Check that the last message is from the retriever service
        assert state["messages"][-1].type == "all_chunks", (
            f"Answer service expects 'all_chunks' message type, "
            f"but received {state['messages'][-1].type}."
        )

        # Get chunks from retriever response
        chunks = state["messages"][-1].content["chunks"]
        
        # Get user query from user input message
        user_input_message = next((msg for msg in state["messages"] if msg.type == "user_input"), None)
        if not user_input_message:
            raise ValueError("User input query not found in state.")
        
        question = user_input_message.content["query"]
        productSpecialtyKey = user_input_message.content["productSpecialtyKey"]
        bucket, directory = productSpecialtyKey
        configs_json = user_input_message.content["config"]
        
        # Get orchestrator group configs
        orchestrator_group = next(
            (group for group in configs_json["group"] if group["name"] == "orchestrator"),
            None
        )
        
        if orchestrator_group is None:
            raise ValueError("Orchestrator group not found in configs")
        
        # Fetch the final step configurations from GCP
        final_step_system_prompt, final_step_template_with_context, final_step_template_without_context, condition_name = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
            bucket_name=bucket,
            directory_name=directory,
            config_names=["final step system prompt", "final step prompt template with context", "final step prompt template without context", "condition name"]
        )

        final_step_system_prompt = PromptTemplate.from_template(final_step_system_prompt)
        final_step_system_prompt = final_step_system_prompt.format(
            condition_name=condition_name
        )

        # Construct the prompt dictionary using GCP configs
        user_prompt = f"""
Please answer the following question:

{question}

"""
        
        # Add context if available
        if chunks and len(chunks) > 0:
            user_prompt += """
Here is some relevant context that may help you answer the question. 

"""
            # Add each context chunk with a separator
            for i, chunk in enumerate(chunks):
                user_prompt += f"""
---- Context Chunk {i+1} ----
{chunk}
"""
            
            user_prompt += """
---- End of Context ----

"""
            # Use the final step prompt template with context from GCP
            user_prompt += final_step_template_with_context
            user_prompt += """
These context chunks also contain
slugs at the beginning. While answering, make use of these slugs to embed them in markdown format. Always provide the slugs from the context if it has them
"""
        else:
            # Use the final step prompt template without context from GCP
            user_prompt += final_step_template_without_context
        
        prompt_dict = {
            "system": final_step_system_prompt,
            "user": user_prompt
        }

        writer = get_stream_writer()
        try:
            req = QuestionRequest(
                prompt_dict=prompt_dict,
                productSpecialtyKey="/".join(productSpecialtyKey),
                stream=True
            )
            resp_gen: Iterator[AnswerResponse] = answer_question(req)
            answer_chunks = []
            for chunk in resp_gen:
                writer({"answer_chunk": chunk.get("answer")})
                answer_chunks.append(chunk.get("answer"))
            answer = "".join(answer_chunks)
            now = datetime.now()
            print(f"[answer_service END] Minute: {now.minute}, Second: {now.second}")
            return {
                "messages": [
                    message_item(
                        type="answer_response",
                        content={"answer": answer}
                    )
                ]
            }

        except Exception as e:
            log_error(Error(
                module="query_enrichment_hyde_rag",
                code=1008,
                description=f"Error in answer_question function: {str(e)}",
                exception=e
            ), Severity.ERROR)
            now = datetime.now()
            print(f"[answer_service END-EXCEPTION] Minute: {now.minute}, Second: {now.second}")
            raise ValueError(f"Answer service failed: {str(e)}")

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1009,
            description=f"An error occurred in the answer service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        now = datetime.now()
        print(f"[answer_service END-EXCEPTION] Minute: {now.minute}, Second: {now.second}")
        raise e
        raise e
