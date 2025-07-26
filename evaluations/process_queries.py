import requests
import pandas as pd
import json

def get_ai_response(question):
    url = "https://answer-dev-66500298613.us-central1.run.app/answer"
    headers = {
        'Content-Type': 'application/json'
    }
    payload = {
        "question": question
    }
    response = requests.post(url, headers=headers, json=payload)
    if response.status_code == 200:
        data = response.json()
        return data.get('answer', "")
    else:
        print(f"Error getting AI response for query '{question}': {response.status_code}")
        return ""

def get_retrieved_context(query):
    url = "https://retriever-dev-66500298613.us-central1.run.app/retrieve"
    headers = {
        'Content-Type': 'application/json'
    }
    payload = {
        "query": query
    }
    response = requests.post(url, headers=headers, json=payload)
    if response.status_code == 200:
        data = response.json()
        return data.get('chunks', [])
    else:
        print(f"Error getting retrieved context for query '{query}': {response.status_code}")
        return []

# Load the CSV file
df = pd.read_csv("/home/icliniq/evaluation-project/toGetReponseandChunk.csv")  

def process_query_and_response(row):
    query = row['query']
    
    ai_response = get_ai_response(query)
    
    retrieved_chunks = get_retrieved_context(query)
    
    for i, chunk in enumerate(retrieved_chunks):
        row[f'retrieved_context_{i+1}'] = f'"{chunk}"'  

    # Add AI response
    row['ai_response'] = f'"{ai_response}"'  
    return row

df = df.apply(process_query_and_response, axis=1)

df.to_csv("processed_output.csv", index=False)

print("CSV processed and saved as 'processed_output.csv'.")
