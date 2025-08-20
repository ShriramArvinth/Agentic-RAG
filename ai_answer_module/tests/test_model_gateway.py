import sys
from pathlib import Path
import asyncio
# Add src directory to path for ai_answer package
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'ai_answer_module'))
from src.ai_answer.answer import QuestionRequest, AnswerResponse, answer_question

async def main():
    # prompt_dict = {
    #     "system": "you are an expert on weight loss drugs",
    #     "user": "what are uses of weight loss drugs? and what are its side effects? and include any additional information you have on weight loss drugs."
    # }
    prompt_dict = {
        "system": "You are a helpful assistant",
        "user": "what is the capital of France?"
    }
    json_schema = {
        "title": "schema_for_answering",
        "description": "JSON schema for the response from the LLM.",
        "type": "object",
        "properties": {
            "uses": {
                "type": "array",
                "items": {
                    "type": "string"
                },
                "description": "List of uses for weight loss drugs."
            },
            "side_effects": {
                "type": "array",
                "items": {
                    "type": "string"
                },
                "description": "List of side effects for weight loss drugs."
            },
            "additional_info": {
                "type": "string",
                "description": "Any additional information about weight loss drugs."
            }
        }
    }
    model_configs = {
        "temperature": 0.5,
        "max_tokens": 1000,
        "top_k": 40  # Re-enabled since we now use actual provider instead of hardcoded "openai"
        # top_p can also be added for providers that support it
    }
    
    # Test non-streaming response
    req = QuestionRequest(
        prompt_dict=prompt_dict,
        productSpecialtyKey="tes-configs/wld",
        # json_schema=json_schema,
        model_configs=model_configs,
        model_name="gemini-pro",
        stream=False
    )
    
    print("Testing non-streaming response...")
    resp: AnswerResponse = await answer_question(req)
    print("Non-streaming response:", resp.get("answer"))
    
    # Test streaming response
    print("\nTesting streaming response...")
    req_stream = QuestionRequest(
        prompt_dict=prompt_dict,
        productSpecialtyKey="tes-configs/wld",
        model_configs=model_configs,
        model_name="gemini-pro",
        stream=True
    )
    
    stream_response = await answer_question(req_stream)
    print("Streaming response:")
    async for chunk in stream_response:
        print("Chunk:", chunk.get("answer"), end="", flush=True)
    print()  # New line after streaming

if __name__ == "__main__":
    asyncio.run(main())