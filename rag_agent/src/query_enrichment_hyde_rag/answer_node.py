import json
from typing import AsyncGenerator
from .shared_types import State, message_item
from shared_kernel.utils import execution_time_info
from shared_kernel.error_logger import log_info, Info, log_error, Severity, Error, log_debug, Debug
from shared_kernel import ensure_trace
from shared_kernel.fetch_configs import fetch_service_specific_configs
from langchain.prompts import PromptTemplate
from ai_answer.answer import QuestionRequest, AnswerResponse, answer_question
from langgraph.config import get_stream_writer

async def answer_service(state: State):
    
    trace = ensure_trace(state.get("trace"), "answer_service")
    
    log_debug(trace, Debug(
        module="answer_service",
        message=execution_time_info(
            function_name="answer_service",
            description="Generate answer using LLM with retrieved context",
            status="START"
        )
    ))
    try:
        # Check that the last message is from the retriever service
        assert state["messages"][-1].type == "reranked_chunks", (
            f"Answer service expects 'reranked_chunks' message type, "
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
        
        final_step_system_prompt, final_step_template_with_context, final_step_template_without_context, condition_name, final_answer_model = fetch_service_specific_configs(
            trace=trace,
            module_name="orchestrator",
            bucket_name=bucket,
            directory_name=directory,
            config_names=["final step system prompt", "final step prompt template with context", "final step prompt template without context", "condition name", "final answer model"]
        )

        for item in final_answer_model:
            if item["name"] == "model name":
                model_name = item["value"]
            elif item["name"] == "model params":
                model_configs = json.loads(item["value"])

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
- When you use any information from a context chunk, **embed the corresponding slug(s) as markdown links** in your answer, at the relevant part of the text.
    - The slug(s) are always provided at the top of each chunk, one per line, starting with '# ' (e.g., '# article/article-name').
    - If multiple slugs are present at the top of a chunk, use all relevant slugs as links if you cite information from that chunk.
    - For example, you might write: [as described here](# article/article-name)
- Only use information from the provided context, and ignore information not present in the context chunks.
- Do **not** mention the chunk numbers in your answer.

"""
        else:
            # Use the final step prompt template without context from GCP
            user_prompt += final_step_template_without_context
        
        prompt_dict = {
            "system": final_step_system_prompt,
            "user": user_prompt
        }

        # Build conversation_history from all_queries_answers if present (exclude last active question)
        all_qas = user_input_message.content.get("all_queries_answers") or []
        conversation_history = []
        if len(all_qas) > 1:
            # Exclude last element (active question with empty answer)
            for qa in all_qas[:-1]:
                q = qa.get("question") if isinstance(qa, dict) else None
                a = qa.get("answer") if isinstance(qa, dict) else None
                if q:
                    conversation_history.append({"question": q, "answer": a or ""})

        writer = get_stream_writer()
        req = QuestionRequest(
            prompt_dict=prompt_dict,
            productSpecialtyKey="/".join(productSpecialtyKey),
            model_configs=model_configs,
            model_name=model_name,
            stream=True,
            trace=trace,
            conversation_history=conversation_history if conversation_history else None
        )
        resp_gen = await answer_question(req)
        log_debug(trace, Debug(
            module="answer_service",
            message=execution_time_info(
                function_name="answer_service",
                description="Starting to stream answer chunks",
                status="START"
            )
        ))
        answer_chunks = []
        first_chunk = True
        async for chunk in resp_gen:
            writer({"answer_chunk": chunk.get("answer")})
            answer_chunks.append(chunk.get("answer"))
            if first_chunk:
                log_debug(trace, Debug(
                    module="answer_service",
                    message=execution_time_info(
                        function_name="answer_service",
                        description="Successfully generated first answer chunk using LLM",
                        status="END"
                    )
                ))
                first_chunk = False
        answer = "".join(answer_chunks)
        log_info(trace, Info(
            module="answer_service",
            message=(
                "Successfully generated complete answer using LLM"
                f"{answer}"
            )
        ))
        return {
            "messages": [
                message_item(
                    type="answer_response",
                    content={"answer": answer}
                )
            ]
        }
    
    
    except Exception as e:
        log_error(trace, Error(
            module="query_enrichment_hyde_rag",
            code=1009,
            description=f"An error occurred in the answer service: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e
