from sentence_transformers import SentenceTransformer, CrossEncoder
import os
import time
import requests.exceptions

def download_model(model_path, model_name, max_retries=3):
    """Download a Sentence Transformer model with simple retry logic"""
    print(f"Downloading model {model_name} to {model_path}")
    
    if not os.path.exists(model_path):
        os.makedirs(model_path)
    
    for attempt in range(1, max_retries + 1):
        try:
            # Download the model
            model = SentenceTransformer(model_name)
            
            # Save to specified path
            model.save(model_path)
            
            print(f"Successfully downloaded {model_name}")
            
            # Quick verification
            test_model = SentenceTransformer(model_path)
            test_model.encode("Test sentence")
            print("Model verified and working correctly")
            return
            
        except (requests.exceptions.ChunkedEncodingError, requests.exceptions.RequestException) as e:
            print(f"Attempt {attempt}/{max_retries} failed: {str(e)}")
            if attempt < max_retries:
                wait_time = 5 * attempt  # Increase wait time with each retry
                print(f"Waiting {wait_time} seconds before retrying...")
                time.sleep(wait_time)
            else:
                print(f"Failed to download after {max_retries} attempts.")
                print("The model may be partially downloaded. Try running the script again.")

# New function to download and save a CrossEncoder model
def download_cross_encoder_model(model_path, model_name, max_retries=3):
    """Download a CrossEncoder model with simple retry logic"""
    print(f"Downloading cross-encoder model {model_name} to {model_path}")

    if not os.path.exists(model_path):
        os.makedirs(model_path)

    for attempt in range(1, max_retries + 1):
        try:
            # Download the cross-encoder model
            model = CrossEncoder(model_name)

            # Save to specified path
            model.save(model_path)

            print(f"Successfully downloaded {model_name}")

            # Quick verification
            test_model = CrossEncoder(model_path)
            test_model.predict([("test query", "test chunk")])
            print("Cross-encoder model verified and working correctly")
            return

        except (requests.exceptions.ChunkedEncodingError, requests.exceptions.RequestException) as e:
            print(f"Attempt {attempt}/{max_retries} failed: {str(e)}")
            if attempt < max_retries:
                wait_time = 5 * attempt
                print(f"Waiting {wait_time} seconds before retrying...")
                time.sleep(wait_time)
            else:
                print(f"Failed to download after {max_retries} attempts.")
                print("The model may be partially downloaded. Try running the script again.")

# Download PubMedBERT embedding model
if __name__ == "__main__":
    download_model('models/pubmedbert-base-embeddings', 'NeuML/pubmedbert-base-embeddings')

    # Download cross-encoder model for reranking
    download_cross_encoder_model('models/cross-encoder-ms-marco-MiniLM-L-6-v2', 'cross-encoder/ms-marco-MiniLM-L-6-v2')