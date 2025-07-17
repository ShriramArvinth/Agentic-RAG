import sys
from typing import Iterator
from pathlib import Path
# Add src directory to path for model_gateway package
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'ai_answer_module'))
from src.ai_answer.answer import QuestionRequest, AnswerResponse, answer_question

def main():
    prompt_dict = {
        "system": "you are an expert on weight loss drugs",
        "user": "what are uses of weight loss drugs? and what are its side effects? and include any additional information you have on weight loss drugs."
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
    req = QuestionRequest(
        prompt_dict=prompt_dict,
        productSpecialtyKey="tes-configs/wld",
        # json_schema=json_schema,
        stream=False
    )
    # resp: Iterator[AnswerResponse] = answer_question(req)
    # for _ in resp:
    #     print(_.get("answer"))
    resp: AnswerResponse = answer_question(req)
    print(resp.get("answer"))

if __name__ == "__main__":
    main()