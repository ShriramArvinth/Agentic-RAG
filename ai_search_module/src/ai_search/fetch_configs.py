from typing import Optional, Any
from google.oauth2 import service_account
from google.cloud.storage import Client
from ai_search.error_logger import Error, Severity, log_error

# Accept service_account_info as a dict (parsed JSON)
def authenticate_gcp(service_account_info: dict[str, Any]) -> Optional[Client]:
    try:
        credentials = service_account.Credentials.from_service_account_info(service_account_info)
        storage_client = Client(credentials=credentials)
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

def fetch_initial_config(bucket_name: str, directory_name: str, service_account_info: dict[str, Any]) -> str:
    config_contents_list = fetch_data_files_from_gcs(
        bucket_name=bucket_name,
        directory_name=directory_name,
        file_paths_in_bucket=["configs.json"],
        service_account_info=service_account_info
    )
    return config_contents_list[0]

def fetch_data_files_from_gcs(
    bucket_name: str,
    directory_name: str,
    file_paths_in_bucket: list[str],
    service_account_info: dict[str, Any]
) -> list[str]:
    try:
        client = authenticate_gcp(service_account_info)
        if client is None:
            raise Exception("GCP authentication failed")

        if not directory_name.endswith('/'):
            directory_name += '/'
        
        #tes-configs
        bucket = client.bucket(bucket_name)
        all_contents: list[str] = []

        #/wld/configs.json
        #/wld/retriever/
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