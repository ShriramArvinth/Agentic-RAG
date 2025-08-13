from google.oauth2 import service_account
from google.cloud.storage import Client, transfer_manager
from pathlib import Path

def download_gcs_bucket(bucket_name):
    """Downloads all blobs from a bucket to a local directory."""
    storage_client = Client()

    destination_directory = Path(__file__).parent.parent.parent / "gcp_download"
    destination_directory.mkdir(parents=True, exist_ok=True)

    max_results = 1000
    workers = 8

    bucket = storage_client.bucket(bucket_name)
    blob_names = [blob.name for blob in bucket.list_blobs(max_results=max_results)]

    results = transfer_manager.download_many_to_path(
        bucket, blob_names, destination_directory=str(destination_directory), max_workers=workers
    )

    for name, result in zip(blob_names, results):
        if isinstance(result, Exception):
            print(f"Failed to download {name} due to: {result}")
        else:
            print(f"Downloaded {name} to {destination_directory / name}.")

    return destination_directory

def download_gcs_folder(gcs_path, destination_directory, workers=8):
    """Downloads all blobs with the specified prefix from the bucket.

    The GCS path should be in the format 'bucket_name/folder_name'.

    Args:
        gcs_path (str): The GCS path including bucket and folder prefix.
        destination_directory (str or Path): The local directory to download to.
        workers (int): The maximum number of processes to use for the operation.
                       Defaults to 8.
    """
    try:
        bucket_name, folder_name = gcs_path.split('/', 1)
    except ValueError:
        print(f"Error: Invalid GCS path '{gcs_path}'. It must be in the format 'bucket_name/folder_prefix'.")
        return

    storage_client = Client()

    # Ensure destination is a Path object and exists
    destination_directory = Path(destination_directory)
    destination_directory.mkdir(parents=True, exist_ok=True)

    bucket = storage_client.bucket(bucket_name)

    blob_names = [blob.name for blob in bucket.list_blobs(prefix=folder_name)]
    print(f"blob_names: {blob_names}")

    if not blob_names:
        print(f"No objects found with the prefix '{folder_name}' in bucket '{bucket_name}'.")
        return

    print(f"Downloading {len(blob_names)} objects from '{folder_name}' in '{bucket_name}' to '{destination_directory}'...")
    
    relative_blob_paths = [blob.name[len(folder_name):] for blob in bucket.list_blobs(prefix=folder_name) if blob.name[len(folder_name):]]
    print(f"Relative blob paths: {relative_blob_paths}")
    results = transfer_manager.download_many_to_path(
        bucket=bucket,
        blob_names=relative_blob_paths,
        destination_directory=str(destination_directory),
        max_workers=workers,
        blob_name_prefix=folder_name
    )

    for name, result in zip(relative_blob_paths, results):
        if isinstance(result, Exception):
            print(f"Failed to download '{name}' due to exception: {result}")
        else:
            relative_path = name[len(folder_name):] if name.startswith(folder_name) else name
            print(f"Downloaded '{name}' to '{destination_directory / relative_path}'.")


if __name__ == "__main__":
    # Example of calling download_folder with a Path object
    datasource_dir = Path(__file__).parent.parent / "datasource"
    download_gcs_folder("indexing-data/tes/wld/", datasource_dir)
