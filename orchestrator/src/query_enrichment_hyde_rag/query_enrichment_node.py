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


def query_enrichment(state: State):
    try:
        assert state["messages"][-1].type == "user_input", f"Expected user_input but got {state['messages'][-1].type}"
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
                module="query_enrichment_node",
                code=1001,
                description=error_msg,
                exception=ValueError(error_msg)
            ), Severity.CRITICAL)
            raise ValueError(error_msg)

        client = Anthropic(api_key=api_key)

        medical_kb_base_info, query_enrichment_model, query_enrichment_prompt_template_str = fetch_service_specific_configs(
            service_specific_configs=orchestrator_group["configs"],
            bucket_name=bucket,
            directory_name=directory,
            config_names=["medical knowledge base details", "query enrichment model", "query enrichment prompt template"]
        )
        
        query_enrichment_prompt_template = PromptTemplate.from_template(query_enrichment_prompt_template_str)
        query_enrichment_prompt = query_enrichment_prompt_template.format(
            medical_kb_base_info=medical_kb_base_info,
            query=query
        )

        response = client.messages.create(
            model=query_enrichment_model,
            max_tokens=1024,
            system=[
                {
                    "type": "text",
                    "text": "You are a helpful assistant" + "\n",
                },
            ],
            messages=[{
                "role": "user",
                "content": query_enrichment_prompt, 
            }],
            stream = False
        )
        
        try:
            enriched_query = json.loads(response.content[0].text, strict=False)["enriched_query"]
        except (KeyError, json.JSONDecodeError) as e:
            raise ValueError(f"Failed to parse enriched query from response: {str(e)}")

        return {
            "retriever_results": [
                message_item(
                    type="query_enrichment_response",
                    content={
                        "enriched_query": enriched_query,
                    }
                )
            ]
        }

    except Exception as e:
        log_error(Error(
            module="query_enrichment_hyde_rag",
            code=1002,
            description=f"An error occurred during query enrichment: {str(e)}",
            exception=e
        ), Severity.ERROR)
        raise e
