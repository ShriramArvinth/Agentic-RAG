import sys
from pathlib import Path
# Add src directory to path for model_gateway package
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from model_gateway.answer import QuestionRequest, AnswerResponse, answer_question

def main():
    prompt_dict = {
        "system": "you are an expert on weight loss drugs",
        "user": "what are weight loss drugs?"
    }
    req = QuestionRequest(
        prompt_dict=prompt_dict,
        productSpecialtyKey="tes-configs/wld"
    )
    resp = answer_question(req)
    print(f"Response: {resp.answer}")

if __name__ == "__main__":
    main()