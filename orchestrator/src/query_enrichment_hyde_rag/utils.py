"""
Utility functions for the query enrichment HYDE RAG module.
"""

from datetime import datetime
from src.fetch_configs import fetch_data_files_from_gcs
from .global_configs import singleton_file_contents


def log_execution_time(function_name: str, description: str, status: str = "START"):
    """
    Log execution time in logfmt format.
    
    Args:
        function_name: Name of the function being logged
        description: Brief description of the operation
        status: Status of the operation (START, END, END-EXCEPTION)
    """
    now = datetime.now()
    timestamp = now.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    print(f"timestamp={timestamp} function={function_name} description=\"{description}\" status={status}")


def log_start(function_name: str, description: str):
    """Log the start of a function execution."""
    log_execution_time(function_name, description, "START")


def log_end(function_name: str, description: str):
    """Log the successful end of a function execution."""
    log_execution_time(function_name, description, "END")


def log_exception(function_name: str, description: str):
    """Log the exception end of a function execution."""
    log_execution_time(function_name, description, "END-EXCEPTION")


def fetch_service_specific_configs(service_specific_configs: dict, config_names: list[str], bucket_name: str, directory_name: str = "") -> list[str]:
    results = []
    file_paths_in_bucket = []
    dict_key = f"{bucket_name}/{directory_name}" if directory_name else bucket_name

    # first pass: separate inline vs file, preserve order
    for name in config_names:
        cfg = next((c for c in service_specific_configs if c["name"] == name), None)
        if cfg is None:
            raise ValueError(f"Config '{name}' not found in service_specific_configs")
        cfg_type = cfg.get("type")
        if cfg_type == "inline":
            results.append(cfg["value"])
        elif cfg_type == "file":
            # Check if file content is already cached in singleton_file_contents
            file_key = f"{dict_key}/{cfg['value']}"
            if file_key in singleton_file_contents:
                results.append(singleton_file_contents[file_key])
            else:
                file_paths_in_bucket.append(cfg["value"])
                results.append(None)
        else:
            raise ValueError(f"Unknown config type '{cfg_type}' for '{name}'")

    # fetch all file-type configs at once (only those not cached)
    if file_paths_in_bucket:
        fetched_files = fetch_data_files_from_gcs(
            bucket_name=bucket_name,
            directory_name=directory_name,
            file_paths_in_bucket=file_paths_in_bucket
        )
    else:
        fetched_files = []

    # second pass: fill in file results in original order and update cache
    file_idx = 0
    for i, val in enumerate(results):
        if val is None:
            file_name = file_paths_in_bucket[file_idx]
            file_key = f"{dict_key}/{file_name}"
            results[i] = fetched_files[file_idx]
            singleton_file_contents[file_key] = fetched_files[file_idx]
            file_idx += 1

    return results
