import json
from typing import Optional
from google.cloud.storage import Client
from src.error_logger import Error, Severity, log_error, Info, log_info
from src.query_enrichment_hyde_rag.global_configs import singleton_config_json, singleton_file_contents

def authenticate_gcp() -> Optional[Client]:
    try:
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
    
# force load all configs
def initialize_configs():
    log_info(Info(
        module="fetch_configs",
        message="Starting configuration initialization"
    ))
    
    bucket_name = "tes-configs"
    directory_names = [
        "wld",
        "t1d",
        "epilepsy_and_seizures"
    ]

    for dir_name in directory_names:
        dict_key = f"{bucket_name}/{dir_name}"
        config_contents_list = fetch_data_files_from_gcs(
            bucket_name=bucket_name,
            directory_name=dir_name,
            file_paths_in_bucket=["configs.json"]
        )
        singleton_config_json[dict_key] = json.loads(config_contents_list[0])

    for key, value in singleton_config_json.items():
        # key in singleton config json = gcp config.json path
        # value in singeton config json = the content of the config.json file
        for group_type in value["group"]:
            for item in group_type["configs"]: 
                # group_type is orchestrator, answer, etc.
                if item.get("type") == "file":
                    file_path = item.get("value")
                    file_contents = fetch_data_files_from_gcs(
                        bucket_name=bucket_name,
                        directory_name=dir_name,
                        file_paths_in_bucket=[file_path]
                    )
                    singleton_file_contents_key = f"{key}/{file_path}"
                    singleton_file_contents[singleton_file_contents_key] = file_contents[0]

    print("configs and file contents initialized successfully.")


# lazy loading if configs are not initialized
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
    singleton_config_json[dict_key] = json.loads(config_contents_list[0])

    return singleton_config_json[dict_key]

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