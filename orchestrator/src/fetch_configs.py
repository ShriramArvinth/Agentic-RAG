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
    

# add a global variable to hold the initial config, key should be string, value should be dict
CONFIG: Dict[str, Any] = {}


def initialize_config(bucket_name: str, directory_name: str, filter_group_names: list[str]) -> Dict[str, Any]:
    """ Initializes the global CONFIG variable by fetching the configuration from GCS.
    Args:
        bucket_name: The name of the GCS bucket.
        directory_name: The directory path within the bucket.
        filter_group_names: List of group names to filter the configurations. if not specified, all groups will be included.
    Returns:
        A dictionary containing the configuration data.
    """
    global CONFIG
    config_contents_list = fetch_data_files_from_gcs(
        bucket_name=bucket_name,
        directory_name=directory_name,
        file_paths_in_bucket=["configs.json"]
    )
    config_content_str = config_contents_list[0]
    if not config_content_str:
        raise ValueError(f"No configuration found in bucket '{bucket_name}' at directory '{directory_name}'")
    parsed_configs = json.loads(config_content_str) 
    
    # Filter groups based on filter_group_names
    groups = parsed_configs.get("group", [])
    if filter_group_names:
        filtered_groups = [g for g in groups if g.get("name") in filter_group_names]
    else:
        filtered_groups = groups

# in the filtered groups, iterate through the configs, find the type key, if it is file, then fetch the file from GCS and replace the value with the content of the file
# if its type = "inline", then keep the value as is, remove the type and description keys
    for group in filtered_groups:
        configs = group.get("configs", [])
        for config in configs:
            if config.get("type") == "file":
                file_path = config.get("value")
                if not file_path:
                    raise ValueError(f"File path not specified for config '{config.get('name')}' in group '{group.get('name')}'")
                file_contents = fetch_data_files_from_gcs(
                    bucket_name=bucket_name,
                    directory_name=directory_name,
                    file_paths_in_bucket=[file_path]
                )
                if not file_contents:
                    raise FileNotFoundError(f"File '{file_path}' not found in bucket '{bucket_name}' at directory '{directory_name}'")
                config["value"] = file_contents[0]
            elif config.get("type") == "inline":
                # Remove type and description keys for inline configs
                config.pop("type", None)
                config.pop("description", None)

    # add each group to the CONFIG dictionary with its name as the key, replace the group if already exists, use group name as the key
    for group in filtered_groups:
        group_name = group.get("name")
        if not group_name:
            raise ValueError("Group name is missing in the configuration")
        CONFIG[group_name] = group
    
    return CONFIG

def get_config_values(group_name: str, config_names: list[str], config_map: Dict[str, Any] = {} ) -> list[Any]:
    """
    Retrieves the values of specified configs from a given group in the CONFIG dictionary.

    Args:
        group_name: The name of the group to look up.
        config_names: List of config names to retrieve.
        config_map: Optional dictionary to override the global CONFIG variable.

    Returns:
        A list of values corresponding to the config_names.
    """
    # create a local config var, use the value from parameter if provided, otherwise use the global CONFIG
    CFG = config_map if config_map else globals().get('CONFIG', {})
    group = CFG.get(group_name)
    if not group:
        raise ValueError(f"Group '{group_name}' not found in configuration")
    configs = group.get("configs", [])
    values = []
    for config_name in config_names:
        config = next((c for c in configs if c.get("name") == config_name), None)
        if config is None:
            raise ValueError(f"Config '{config_name}' not found in group '{group_name}'")
        values.append(config.get("value"))
    return values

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