from google.oauth2 import service_account
import shutil
import os
import json
import vertexai
from google.cloud.storage import Client, transfer_manager
import sys
from pathlib import Path

def init_import_structure():
    sys.path[0] = str(Path(__file__).parent.parent)
    print(sys.path[0])

def download_bucket(bucket_name):

    try:
      service_account_file = "../secrets/service_account.json"
      creds = service_account.Credentials.from_service_account_file(filename = service_account_file)

      storage_client = Client(
          credentials=creds
      )
    except Exception as e:
      print(e)


    """Downloads a blob from the bucket."""

    # The ID of your GCS object
    max_results=1000

    # The path to which the file should be downloaded
    destination_directory = "./gcp_download/"

    workers = 8

    bucket = storage_client.bucket(bucket_name)
    blob_names = [blob.name for blob in bucket.list_blobs(max_results=max_results)]

    results = transfer_manager.download_many_to_path(
        bucket, blob_names, destination_directory=destination_directory, max_workers=workers
    )

    for name, result in zip(blob_names, results):
        # The results list is either `None` or an exception for each blob in
        # the input list, in order.

        if isinstance(result, Exception):
            print("created {} due to: {}".format(name, result))
        else:
            print("Downloaded {} to {}.".format(name, destination_directory + name))

    return destination_directory

def download_folder(bucket_name, folder_name, destination_directory=str, workers=8):
    """Downloads all blobs with the specified prefix from the bucket.

    Args:
        bucket_name (str): The name of the GCS bucket.
        folder_name (str): The name of the folder (prefix) to download.
        destination_directory (str): The local directory to download to.
                                     Defaults to the current working directory.
        workers (int): The maximum number of processes to use for the operation.
                       Defaults to 8.
    """
    service_account_file = "../secrets/service_account.json"
    creds = service_account.Credentials.from_service_account_file(filename=service_account_file)

    storage_client = Client(
        credentials=creds
    )
    
    bucket = storage_client.bucket(bucket_name)

    # List all blobs with the given prefix
    blob_names = [
        blob.name for blob in bucket.list_blobs(prefix=folder_name)
    ]

    if not blob_names:
        print(f"No objects found with the prefix '{folder_name}' in bucket '{bucket_name}'.")
        return

    print(f"Downloading {len(blob_names)} objects from '{folder_name}' in '{bucket_name}' to '{destination_directory}'...")

    results = transfer_manager.download_many_to_path(
        bucket,
        blob_names,
        destination_directory=destination_directory,
        max_workers=workers,
    )

    for name, result in zip(blob_names, results):
        if isinstance(result, Exception):
            print(f"Failed to download '{name}' due to exception: {result}")
        else:
            print(f"Downloaded '{name}' to '{os.path.join(destination_directory, name)}'.")

    # --- Post-processing to move files and clean up folders ---
    print("Download finished. Moving files to root destination directory...")

    moved_files_count = 0
    potential_failures = []

    # Store target filenames to detect potential collisions
    target_filenames = set()
    collisions_detected = False

    for blob_name in blob_names:
        # Construct the path where the file was initially downloaded
        # Handles blob names with or without '/'
        source_path = os.path.join(destination_directory, blob_name)
        print(f"Source path: {source_path}")
    
        # Check if the download for this specific blob might have failed
        # Note: The 'results' list from download_many_to_path contains None for successes
        # and exceptions for failures. A more robust check would involve parsing 'results',
        # but for simplicity, we first check if the source file exists.
        if not os.path.isfile(source_path):
            print(f"Warning: Expected file not found at {source_path}. Skipping move.")
            # You might want to check the 'results' list for the specific error here
            potential_failures.append(blob_name)
            continue # Skip to the next blob

        # Extract the base filename
        file_name = os.path.basename(blob_name)
    
        # Construct the target path in the root destination directory
        target_path = os.path.join(destination_directory, file_name)

        # --- Collision Handling (Important!) ---
        if file_name in target_filenames:
            print(f"ERROR: Filename collision detected for '{file_name}'!")
            print(f"       Cannot move '{source_path}' to '{target_path}' as a file with this name already exists in the destination.")
            print(f"       Please resolve collisions manually or implement a renaming strategy.")
            collisions_detected = True
            # Option 1: Skip this file
            # continue
            # Option 2: Add logic here to rename (e.g., add a suffix)
            # Option 3: Stop processing (as implemented below by the flag)
            # For now, we'll just report and prevent moves if collisions occur.
        else:
            target_filenames.add(file_name)


        # Only move if source and target are different and no collisions detected yet
        if source_path != target_path and not collisions_detected:
            try:
                print(f"Moving '{source_path}' to '{target_path}'")
                shutil.move(source_path, target_path)
                moved_files_count += 1
            except Exception as e:
                print(f"Error moving file {source_path} to {target_path}: {e}")
                potential_failures.append(blob_name)
        elif source_path == target_path:
            # File was already in the root, no move needed, just track filename
            print(f"File '{file_name}' is already in the root destination. No move needed.")
            # No need to add to moved_files_count as it wasn't 'moved' by this script
            pass # Already handled by target_filenames check

    if collisions_detected:
        print("\nFilename collisions were detected. File moving aborted/incomplete.")
        print("Cleanup of directories will be skipped to allow manual inspection.")
    else:
        print(f"\nMoved {moved_files_count} files.")
        if potential_failures:
            print(f"Could not find or move {len(potential_failures)} potential files: {potential_failures}")

        # --- Clean up empty directories ---
        print("Cleaning up empty directories...")
        cleaned_dirs_count = 0
        # Walk the directory tree from bottom up
        for dirpath, dirnames, filenames in os.walk(destination_directory, topdown=False):
            # Don't try to remove the root destination directory itself
            if dirpath == destination_directory:
                continue

            try:
                # Check if directory is empty *after* potential moves
                if not os.listdir(dirpath):
                    print(f"Removing empty directory: {dirpath}")
                    os.rmdir(dirpath)
                    cleaned_dirs_count += 1
            except OSError as e:
                # Directory might not be empty if a file move failed,
                # or if it contained files not part of the blob_names list
                print(f"Could not remove directory {dirpath}: {e}")

        print(f"Removed {cleaned_dirs_count} empty directories.")

    print("Post-processing complete.")

if __name__ == "__main__":
    # Example usage
    init_import_structure()
    bucket_name = "ai_chat_tes_resources"
    folder_name = "tes/wld/knowledge.txt"
    destination_directory = "../datasource/"

    # download_folder(bucket_name, folder_name, destination_directory)