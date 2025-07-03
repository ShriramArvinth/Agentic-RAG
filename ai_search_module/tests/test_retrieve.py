from ai_search.retriever_logic import WeaviateRetriever
import sys
from pathlib import Path
# add src directory to path for ai_search package
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import asyncio
from ai_search.retrieve import AiSearch, QueryRequest, QueryItem
from ai_search.singleton import get_singleton_retriever
import json

# Example: load service account info from a JSON file (update path as needed)
SERVICE_ACCOUNT_PATH = Path(__file__).resolve().parents[1] / 'secrets' / 'buckets_service_account.json'
with open(SERVICE_ACCOUNT_PATH) as f:
    service_account_info = json.load(f)

MODEL_DIR = str(Path(__file__).resolve().parents[1] / 'models')  # update as needed

async def main():
    # build request using Pydantic models
    items = [QueryItem(query="what are weight loss drugs", bias=800)]
    request = QueryRequest(queries=items, productSpecialtyKey="tes-configs/wld")
    ai_search1 = AiSearch(service_account_info=service_account_info, model_dir=MODEL_DIR)
    ai_search2 = AiSearch(service_account_info=service_account_info, model_dir=MODEL_DIR)
    try:
        # Run both requests in parallel
        results1, results2 = await asyncio.gather(
            ai_search1.retrieve_chunks(request),
            ai_search2.retrieve_chunks(request)
        )
        print("First retrieval results:")
        for item in results1:
            print(item)
        print("Second retrieval results:")
        for item in results2:
            print(item)
    except Exception as e:
        print(f"Error during retrieval: {e}")
    finally:
        singleton_retriever: WeaviateRetriever = await get_singleton_retriever()
        await singleton_retriever.close_client()

if __name__ == "__main__":
    asyncio.run(main())
