"""
Utility functions for the query enrichment HYDE RAG module.
"""
from src.fetch_configs import fetch_data_files_from_gcs


def fetch_service_specific_configs(service_specific_configs: dict, config_names: list[str], bucket_name: str, directory_name: str = "") -> list[str]:
    """
    Fetches service-specific configurations from either inline values or GCS files.
    
    Args:
        service_specific_configs: Dictionary containing configuration definitions
        config_names: List of configuration names to fetch
        bucket_name: GCS bucket name for file-type configs
        directory_name: Directory path within the bucket
        
    Returns:
        List of configuration values in the same order as config_names
        
    Raises:
        ValueError: If a config name is not found or has an unknown type
    """
    results = []
    file_paths_in_bucket = []

    # first pass: separate inline vs file, preserve order
    for name in config_names:
        cfg = next((c for c in service_specific_configs if c["name"] == name), None)
        if cfg is None:
            raise ValueError(f"Config '{name}' not found in service_specific_configs")
        cfg_type = cfg.get("type")
        if cfg_type == "inline":
            results.append(cfg["value"])
        elif cfg_type == "file":
            file_paths_in_bucket.append(cfg["value"])
            results.append(None)
        else:
            raise ValueError(f"Unknown config type '{cfg_type}' for '{name}'")

    # fetch all file-type configs at once
    fetched_files = fetch_data_files_from_gcs(
        bucket_name=bucket_name,
        directory_name=directory_name,
        file_paths_in_bucket=file_paths_in_bucket
    )

    # second pass: fill in file results in original order
    file_idx = 0
    for i, val in enumerate(results):
        if val is None:
            results[i] = fetched_files[file_idx]
            file_idx += 1

    return results
