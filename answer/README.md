# Model Gateway Module

This module provides a unified interface for generating answers using various language models, with configuration and prompt management. It is designed to be used as a callable Python function, not as a web server.

## Features
- Accepts structured prompts and configuration keys
- Supports dynamic model selection via config or request
- Handles both plain and structured (JSON schema) outputs
- Centralized error logging and config fetching

## Usage

### Example
```python
from model_gateway.answer import QuestionRequest, answer_question

prompt_dict = {
    "system": "you are an expert on weight loss drugs",
    "user": "what are weight loss drugs?"
}

req = QuestionRequest(
    prompt_dict=prompt_dict,
    productSpecialtyKey="tes-configs/wld"
)

resp = answer_question(req)
print(resp.answer)
```

## API

### `QuestionRequest`
- `prompt_dict`: dict with 'system' and 'user' keys
- `productSpecialtyKey`: str, e.g. `bucket_name/directory_name`
- `model_name`: (optional) override model name
- `json_schema`: (optional) dict for structured output

### `answer_question(request: QuestionRequest) -> AnswerResponse`
- Returns: `AnswerResponse` with `answer` (str or dict)
- Raises: `ValueError` on config or prompt errors

## Testing

A sample test/main script is provided in `tests/test_model_gateway.py`:
```bash
python tests/test_model_gateway.py
```

## Requirements
- Python 3.9+
- Dependencies listed in `pyproject.toml`

## Notes
- This module expects configuration and model files to be available as per your environment setup.
- Error logging is handled via the `error_logger` module.
