from document_fetch import init_import_structure
# Initialize the module import structure
init_import_structure()

import os
import shutil
import json
import logging
import sys
from typing import Optional
import pathlib


# Import from other modules
from src.document_fetch import download_folder
from src.chunk_data import create_nodes
from src.weaviate_vectorstore import create_weaviate_client, create_llamaindex_weaviate_collection, upload_data_to_weaviate

from src.error_logger import (
    Error,
    Severity,
    log_error
)

logger= logging.getLogger(__name__)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format=" %(levelname)s - %(message)s")

class IndexingPipeline:
    def __init__(
        self,
        pipeline_config: dict = json.loads(
            pathlib.Path(__file__).parent.parent.joinpath("configs/pipeline_config.json").read_text()
        ),
    ):
        """
        Initialize the indexing pipeline.
        
        Args:
            bucket_name: Name of the GCP bucket
            folder_name: Name of the folder in the bucket to download
            destination_directory: Directory to download files to
            collection_name: Name of the Weaviate collection to create/use
        """
        self.bucket_name = pipeline_config.get("bucket_name")
        self.folder_name = pipeline_config.get("folder_name")
        self.destination_directory = pipeline_config.get("destination_directory")
        self.collection_name = pipeline_config.get("collection_name")
        self.instance_config = pipeline_config.get("instance_config")
        
        # Ensure the destination directory exists
        os.makedirs(self.destination_directory, exist_ok=True)
        
        logger.info(f"Destination directory {self.destination_directory} created successfully.")

    def fetch_documents(self) -> bool:
        """
        Download documents from GCP bucket.
        
        Returns:
            bool: True if successful, False otherwise
        """
        
        logger.info(f"Fetching documents from bucket '{self.bucket_name}' and folder '{self.folder_name}'")                                                     
        try:
            download_folder(
                self.bucket_name,
                self.folder_name,
                self.destination_directory
            )
            return True
        except Exception as e:
            log_error(
                Error(
                    module="indexing_pipeline",
                    code=100,
                    description=f"Error downloading documents: {str(e)}",
                    excpetion=e
                ),
                Severity.ERROR
            )
            return False

    def process_documents(self):
        """
        Process the downloaded documents and create nodes.
        
        Returns:
            List of nodes created from the documents
        """
        
        logger.info(f"Processing documents in {self.destination_directory}")
        # Assuming create_nodes is a function that processes the documents and creates nodes
        try:
            nodes = create_nodes()
            
            logger.info(f"Created {len(nodes)} nodes from documents")
            return nodes
        except Exception as e:
            log_error(
                Error(
                    module="indexing_pipeline",
                    code=101,
                    description=f"Error processing documents: {str(e)}",
                    excpetion=e
                ),
                Severity.ERROR
            )
            return None

    def upload_to_weaviate(self, nodes):
        """
        Upload nodes to Weaviate.
        
        Args:
            nodes: Nodes to upload to Weaviate
            
        Returns:
            List of IDs for the uploaded nodes, or None if failed
        """
        if not nodes:
            log_error(
                Error(
                    module="indexing_pipeline",
                    code=102,
                    description="No nodes to upload to Weaviate",
                    excpetion=Exception("No nodes to upload to Weaviate")
                ),
                Severity.WARN
            )
            return None
        
        
        logger.info(f"Uploading {len(nodes)} nodes to Weaviate")
        try:
            client = create_weaviate_client(
                host=self.instance_config.get("host"),
                port=self.instance_config.get("port"),
                grpc_port=self.instance_config.get("grpc_port")
            )
            
            # Create collection if it doesn't exist
            create_llamaindex_weaviate_collection(client, self.collection_name)
            
            logger.info(f"Collection '{self.collection_name}' created or already exists")
            
            # Upload nodes
            ids = upload_data_to_weaviate(client, nodes, self.collection_name)
            
            logger.info(f"Uploaded {len(ids)} nodes to Weaviate successfully")
            
            # Close client connection
            client.close()
            logger.info("Weaviate client connection closed successfully")   
            
            
            return ids
        except Exception as e:
            log_error(
                Error(
                    module="indexing_pipeline",
                    code=103,
                    description=f"Error uploading to Weaviate: {str(e)}",
                    excpetion=e
                ),
                Severity.ERROR
            )
            return None

    def cleanup(self):
        """
        Clean up all contents of the destination directory.
        """
        logger.info(f"Cleaning up files in {self.destination_directory}")
        
        try:
            # Remove all files and directories in the destination directory
            for item in os.listdir(self.destination_directory):
                path = os.path.join(self.destination_directory, item)
                if os.path.isdir(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
                
            logger.info(f"Cleaned up files in {self.destination_directory} successfully")
            return True
        except Exception as e:
            log_error(
                Error(
                    module="indexing_pipeline",
                    code=104,
                    description=f"Error cleaning up files: {str(e)}",
                    excpetion=e
                ),
                Severity.ERROR
            )
            return False

    def run(self):
        """
        Run the complete indexing pipeline.
        
        Returns:
            bool: True if successful, False otherwise
        """
        
        logger.info("Starting indexing pipeline")
        
        # Step 1: Fetch documents
        if not self.fetch_documents():
            log_error(
                Error(
                    module="indexing_pipeline",
                    code=105,
                    description="Failed to fetch documents. Stopping pipeline.",
                    excpetion=Exception("Failed to fetch documents. Stopping pipeline.")
                ),
                Severity.ERROR
            )
            return False
        
        # Step 2: Process documents
        nodes = self.process_documents()
        if nodes is None:
            log_error(
                Error(
                    module="indexing_pipeline",
                    code=106,
                    description="Failed to process documents. Stopping pipeline.",
                    excpetion=Exception("Failed to process documents. Stopping pipeline.")
                ),
                Severity.ERROR
            )
            return False
        
        # Step 3: Upload to Weaviate
        ids = self.upload_to_weaviate(nodes)
        if ids is None:
            log_error(
                Error(
                    module="indexing_pipeline",
                    code=107,
                    description="Failed to upload to Weaviate. Stopping pipeline.",
                    excpetion=Exception("Failed to upload to Weaviate. Stopping pipeline.")
                ),
                Severity.ERROR
            )
            return False
        
        # Step 4: Cleanup
        if not self.cleanup():
            log_error(
                Error(
                    module="indexing_pipeline",
                    code=108,
                    description="Failed to clean up files. Some files may remain.",
                    excpetion=Exception("Failed to clean up files. Some files may remain.")
                ),
                Severity.WARN
            )
        
        
        logger.info("Indexing pipeline completed successfully")
        return True


def main():
    """
    Main function to run the indexing pipeline.
    """
    # Example usage with default parameters
    pipeline = IndexingPipeline(
        pipeline_config=json.loads(
            pathlib.Path(__file__).parent.parent.joinpath("configs/pipeline_config.json").read_text()
        )
    )
    
    success = pipeline.run()
    if success:
        
        logger.info("Pipeline executed successfully")
    else:
        log_error(
            Error(
                module="indexing_pipeline",
                code=109,
                description="Pipeline execution failed",
                excpetion=Exception("Pipeline execution failed")
            ),
            Severity.ERROR
        )
    
    return success


if __name__ == "__main__":
    main()