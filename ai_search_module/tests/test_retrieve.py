import sys
import os
from pathlib import Path
# add src directory to path for ai_search package
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import asyncio
from ai_search.retrieve import AiSearch, QueryRequest, QueryItem
import json

# Example: load service account info from a JSON file (update path as needed)
SERVICE_ACCOUNT_PATH = Path(__file__).resolve().parents[2] / 'secrets' / 'buckets_service_account.json'
with open(SERVICE_ACCOUNT_PATH) as f:
    service_account_info = json.load(f)

MODEL_DIR = str(Path(__file__).resolve().parents[2] / 'models')  # update as needed

async def main():
    # build request using Pydantic models
    items = [QueryItem(query="what are weight loss drugs", bias=800)]
    request = QueryRequest(queries=items, productSpecialtyKey="tes-configs/wld")
    ai_search = AiSearch(service_account_info=service_account_info, model_dir=MODEL_DIR)
    await ai_search.setup()
    try:
        results = await ai_search.retrieve_chunks(request)
        print("Retrieval results:")
        for item in results:
            print(item)
    except Exception as e:
        print(f"Error during retrieval: {e}")
    finally:
        await ai_search.close()

if __name__ == "__main__":
    asyncio.run(main())
