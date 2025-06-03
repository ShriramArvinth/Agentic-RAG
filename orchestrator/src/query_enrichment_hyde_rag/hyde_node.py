import os
import json
from dotenv import load_dotenv
from anthropic import Anthropic
from langchain.prompts import PromptTemplate
from .shared_types import State, message_item
from .utils import fetch_service_specific_configs
from src.error_logger import log_error, Severity, Error

# Load environment variables from .env file
load_dotenv()


def hypothetical_document_embeddings(state: State):
    try:
        assert state["messages"][-1].type == "user_input", f"Expected user_input but got: {state['messages'][-1].type}"
        query = state["messages"][-1].content["query"]
        bucket, directory = state["messages"][-1].content["productSpecialtyKey"]
        configs_json = state["messages"][-1].content["config"]
        orchestrator_group = next(
            (group for group in configs_json["group"] if group["name"] == "orchestrator"),
            None
        )
        
        # Get API key with error handling
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            error_msg = "ANTHROPIC_API_KEY environment variable is not set or empty"
            log_error(Error(
                module="hyde_node",
                code=1001,
                description=error_msg,
                exception=ValueError(error_msg)
            ), Severity.CRITICAL)
            raise ValueError(error_msg)

        client = Anthropic(api_key=api_key)

        medical_kb_base_info, hyde_model, hyde_query_prompt_template = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
            bucket_name=bucket,
            directory_name=directory,
            config_names=["medical knowledge base details", "hyde model", "hyde query prompt template"] 
        )
        
        hyde_query_prompt_template = PromptTemplate.from_template(hyde_query_prompt_template)
        hyde_prompt = hyde_query_prompt_template.format(
            medical_kb_base_info=medical_kb_base_info,
            query=query
        )

        response = client.messages.create(
            model=hyde_model,
            max_tokens=1024,
            system=[
                {
                    "type": "text",
                    "text": "You are a helpful assistant" + "\n",
                },
            ],
            messages=[{
                "role": "user",
                "content": hyde_prompt,
            }],
            stream=False
        )

        try:
            hyde_query = json.loads(response.content[0].text, strict=False)["hyde_query"]
        except (KeyError, json.JSONDecodeError) as e:
            print(e)
            print(e.doc.split('\n')[e.lineno - 1])
            print("-" * (e.colno - 1) + "^")
            raise ValueError(f"Failed to parse hyde query from response: {str(e)}")

        return {
            "retriever_results": [
                message_item(
                    type="hyde_response",
                    content={
                        "hyde_query": hyde_query,
                    }
                )
            ]
        }

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1001,
            description=f"An error occurred during hypothetical document embeddings: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e
