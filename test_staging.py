import requests
import time
import threading
import uuid


url = "https://rag-agent-staging-66500298613.us-central1.run.app/query"

headers = {
    "x-api-key": "v4ltt3Lbyx-Gk9f4GlkpK-07oTn6v4Dl",
    "Content-Type": "application/json"
}


def fire_and_forget(i):
    request_id = str(uuid.uuid4())  # Generate a unique ID
    data = {
        "request_id": request_id,
        "productSpecialtyKey": "tes/epilepsy_and_seizures",
        "followups_enabled": True,
        "chatTitle_enabled": True,
        "queries": [
            {
                "questionNo": "1",
                "question": f"What is epilepsy? [#{i+1}]",
                "answer": "",
                "followupQuestions": []
            }
        ]
    }
    print(f"Request {i+1} sent with ID: {request_id}")
    requests.post(url, headers=headers, json=data)

for i in range(2):
    threading.Thread(target=fire_and_forget, args=(i,)).start()
    time.sleep(1)