import os
import json
from typing import Optional
from google.cloud.storage import Client
from .error_logger import Error, Severity, log_error, Info, log_info, create_default_trace
from .singleton_store import singleton_config_json, singleton_file_contents

def authenticate_gcp(trace: dict) -> Optional[Client]:
    try:
        storage_client = Client()
        return storage_client
        
    except Exception as e:
        log_error(
            trace,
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
def _extract_bucket_names(startup_configs_json):
    """
    Extract unique bucket names from startup configs.
    :param startup_configs_json: dict loaded from startup_configs.json
    :return: set of unique bucket names
    """
    bucket_names = set()
    for value in startup_configs_json.values():
        if isinstance(value, str) and "/" in value:
            bucket = value.split("/")[0]
            bucket_names.add(bucket)
    return bucket_names

def initialize_configs(trace: dict, startup_configs_json):
    if not trace:
        raise Exception("initialize_configs requires a trace dict containing an 'id'")

    try:
        log_info(trace, Info(module="fetch_configs", message="Starting configuration initialization"))

        bucket_names = _extract_bucket_names(startup_configs_json)
        all_values = list(startup_configs_json.values())
        
        config_buckets_path = "../config_buckets"
        for bucket in bucket_names:
            dest_dir = os.path.join(config_buckets_path, bucket)
            download_bucket(bucket, destination_directory=dest_dir)

        for dir_name in all_values:
            dict_key = dir_name
            config_json_path = os.path.join(config_buckets_path, dir_name, "configs.json")
            with open(config_json_path, "r") as f:
                config_contents_list = json.load(f)
            singleton_config_json[dict_key] = config_contents_list

        for key, value in singleton_config_json.items():
            # key in singleton config json = gcp config.json path
            # value in singeton config json = the content of the config.json file
            for group_type in value["group"]:
                for item in group_type["configs"]: 
                    # group_type is orchestrator, answer, etc.
                    if item.get("type") == "file":
                        file_path = item.get("value")
                        with open(os.path.join(config_buckets_path, key, file_path), 'r', encoding='utf-8') as f:
                            file_contents = f.read()
                        singleton_file_contents[f"{key}/{file_path}"] = file_contents

        log_info(trace, Info(module="fetch_configs", message="Configuration initialization completed successfully"))

    except Exception as e:
        log_error(
            create_default_trace(function_name="initialize_configs"),
            Error(
                module="fetch_configs",
                code=1001,
                description=f"Failed during initialize_configs: {e}",
                exception=e
            ),
            Severity.ERROR
        )
        raise


def download_bucket(bucket_name, destination_directory="", workers=8, max_results=1000):
    """Download all of the blobs in a bucket, concurrently in a process pool."""
    from google.cloud.storage import Client, transfer_manager
    import os
    os.makedirs(destination_directory, exist_ok=True)
    storage_client = Client()
    bucket = storage_client.bucket(bucket_name)
    blob_names = [blob.name for blob in bucket.list_blobs(max_results=max_results)]
    results = transfer_manager.download_many_to_path(
        bucket, blob_names, destination_directory=destination_directory, max_workers=workers
    )
    for name, result in zip(blob_names, results):
        if isinstance(result, Exception):
            print(f"Failed to download {name} due to exception: {result}")
        else:
            print(f"Downloaded {name} to {os.path.join(destination_directory, name)}.")


def lazy_fetch_configs(trace: dict, bucket_name: str, directory_name: str) -> str:
    print(f"lazy fetching configs for {bucket_name}/{directory_name}")
    dict_key = f"{bucket_name}/{directory_name}"

    config_contents_list = fetch_data_files_from_gcs(
        trace=trace,
        bucket_name=bucket_name,
        directory_name=directory_name,
        file_paths_in_bucket=["configs.json"]
    )

    singleton_config_json[dict_key] = json.loads(config_contents_list[0])

    return singleton_config_json[dict_key]

def fetch_data_files_from_gcs(trace: dict, bucket_name: str, directory_name: str, file_paths_in_bucket: list[str]) -> list[str]:
    try:
        client = authenticate_gcp(trace)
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
            trace,
            Error(
                module="fetch_configs",
                code=3003,
                description=log_description,
                exception=e
            ),
            Severity.ERROR
        )
        raise

def _get_config_group(configs_json: dict, module_name: str) -> Optional[dict]:
    """Get the config group for a specific module."""
    return next(
        (group for group in configs_json["group"] if group["name"] == module_name),
        None
    )

def _process_config_item(cfg: dict, dict_key: str) -> tuple[Optional[str], Optional[str]]:
    """Process a single config item and return its value and file path if needed."""
    cfg_type = cfg.get("type")
    if cfg_type == "inline":
        return cfg["value"], None
    elif cfg_type == "file":
        file_key = f"{dict_key}/{cfg['value']}"
        if file_key in singleton_file_contents:
            return singleton_file_contents[file_key], None
        return None, cfg["value"]
    else:
        raise ValueError(f"Unknown config type '{cfg_type}'")

def fetch_service_specific_configs(trace: dict, module_name: str, config_names: list[str], bucket_name: str, directory_name: str = "") -> list[str]:
    dict_key = f"{bucket_name}/{directory_name}"
    configs_json = singleton_config_json.get(dict_key) or lazy_fetch_configs(trace, bucket_name, directory_name)
    
    config_group = _get_config_group(configs_json, module_name)
    if config_group is None:
        raise ValueError(f"Module '{module_name}' not found in configs")

    results = []
    file_paths_in_bucket = []

    # Process configs and collect file paths
    for name in config_names:
        cfg = next((c for c in config_group["configs"] if c["name"] == name), None)
        if cfg is None:
            raise ValueError(f"Config '{name}' not found in service_specific_configs")
        
        value, file_path = _process_config_item(cfg, dict_key)
        results.append(value)
        if file_path:
            file_paths_in_bucket.append(file_path)

    # Fetch and process file contents if needed
    if file_paths_in_bucket:
        print(f"lazy fetching configs {file_paths_in_bucket}")
        fetched_files = fetch_data_files_from_gcs(
            trace=trace,
            bucket_name=bucket_name,
            directory_name=directory_name,
            file_paths_in_bucket=file_paths_in_bucket
        )
        
        # Update results and cache
        file_idx = 0
        for i, val in enumerate(results):
            if val is None:
                file_name = file_paths_in_bucket[file_idx]
                file_key = f"{dict_key}/{file_name}"
                results[i] = fetched_files[file_idx]
                singleton_file_contents[file_key] = fetched_files[file_idx]
                file_idx += 1

    return results