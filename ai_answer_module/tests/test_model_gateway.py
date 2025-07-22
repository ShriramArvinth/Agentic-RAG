import sys
from typing import Iterator
from pathlib import Path
# Add src directory to path for ai_answer package
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'ai_answer_module'))
from src.ai_answer.answer import QuestionRequest, AnswerResponse, answer_question

def main():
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
        "top_p": 0.9,
        "top_k": 50
    }
    req = QuestionRequest(
        prompt_dict=prompt_dict,
        productSpecialtyKey="tes-configs/wld",
        # json_schema=json_schema,
        model_configs=model_configs,
        model_name="gemini-2.5-pro",
        stream=False
    )
    # resp: Iterator[AnswerResponse] = answer_question(req)
    # for _ in resp:
    #     print(_.get("answer"))
    resp: AnswerResponse = answer_question(req)
    print(resp.get("answer"))

if __name__ == "__main__":
    main()