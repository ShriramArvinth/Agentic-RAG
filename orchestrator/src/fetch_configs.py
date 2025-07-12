import json

from pathlib import Path
from typing import Optional, Dict, Any
from google.oauth2 import service_account
from google.cloud.storage import Client
from src.error_logger import Error, Severity, log_error
# Import the global configs dict
from src.query_enrichment_hyde_rag.global_configs import singleton_config_json

def authenticate_gcp() -> Optional[Client]:
    try:
        # service_account_path = Path(__file__).parent.parent / "secrets" / "buckets_service_account.json"
        # if not service_account_path.exists():
        #     raise FileNotFoundError(f"Service account file not found at {service_account_path}")
        # credentials = service_account.Credentials.from_service_account_file(
        #     filename=str(service_account_path)
        # )
        
        storage_client = Client()
        return storage_client
        
    except Exception as e:
        log_error(
            Error(
                module="fetch_configs",
                code=1002,
                description=f"Error authenticating to GCP: {e}",
                exception=e
            ),
            Severity.ERROR
        )
        return None



def fetch_initial_config(bucket_name: str, directory_name: str) -> str:
    # Compose a key for the global dict
    dict_key = f"{bucket_name}/{directory_name}"

    # Check if config is already present in the global dict
    if dict_key in singleton_config_json:
        # Return from global dict
        return singleton_config_json[dict_key]

    # If not present, fetch from GCS
    config_contents_list = fetch_data_files_from_gcs(
        bucket_name=bucket_name,
        directory_name=directory_name,
        file_paths_in_bucket=["configs.json"]
    )

    # Store in global dict for future use
    singleton_config_json[dict_key] = config_contents_list[0]

    return config_contents_list[0]

def fetch_data_files_from_gcs(bucket_name: str, directory_name: str, file_paths_in_bucket: list[str]) -> list[str]:
    try:
        client = authenticate_gcp()
        if client is None:
            raise Exception("GCP authentication failed")

        if not directory_name.endswith('/'):
            directory_name += '/'
        
        #tes-configs
        bucket = client.bucket(bucket_name)
        all_contents: list[str] = []

        #/wld/configs.json
        #/wld/orchestrator/
        for file_path in file_paths_in_bucket:
            target_blob_path = f"{directory_name}{file_path}"
            blob = bucket.blob(target_blob_path)
            
            if not blob.exists():
                raise FileNotFoundError(f"File {target_blob_path} not found in bucket {bucket_name}")
            
            content_bytes = blob.download_as_bytes()
            content_str = content_bytes.decode('utf-8')
            all_contents.append(content_str)
            
        return all_contents
        
    except Exception as e:
        log_description = f"Error fetching one or more files from directory '{directory_name}' in bucket '{bucket_name}': {e}"
        log_error(
            Error(
                module="fetch_configs",
                code=3003,
                description=log_description,
                exception=e
            ),
            Severity.ERROR
        )
        raise