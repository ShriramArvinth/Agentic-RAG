import sys
from pathlib import Path
sys.path[0] = str(Path(__file__).parent.parent)
print(sys.path[0])

import os
import shutil
import json
import logging
import pathlib


# Import from other modules
from src.document_fetch import download_folder
from src.chunk_data import create_nodes
from src.weaviate_vectorstore import create_weaviate_client, create_llamaindex_weaviate_collection, upload_data_to_weaviate

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("IndexingPipeline")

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
        self.knowledge_type = pipeline_config.get("knowledge_type")
        self.expected_section_count = pipeline_config.get("sections_count")
        
        # Ensure the destination directory exists
        os.makedirs(self.destination_directory, exist_ok=True)
        

    def fetch_documents(self) -> bool:
        """
        Download documents from GCP bucket.
        
        Returns:
            bool: True if successful, False otherwise
        """
        logger.info(f"Downloading documents from {self.bucket_name}/{self.folder_name} to {self.destination_directory}")
        try:
            download_folder(
                self.bucket_name,
                self.folder_name,
                self.destination_directory
            )
            return True
        except Exception as e:
            logger.error(f"Error fetching documents: {str(e)}")
            return False

    def process_documents(self):
        """
        Process the downloaded documents and create nodes.
        
        Returns:
            List of nodes created from the documents
        """
        logger.info("Processing documents and creating nodes")
        try:
            nodes = create_nodes(
                expected_section_count=self.expected_section_count,
                knowledge_type=self.knowledge_type,
            )
            logger.info(f"Created {len(nodes)} nodes from documents")
            return nodes
        except Exception as e:
            logger.error(f"Error processing documents: {str(e)}")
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
            logger.error("No nodes to upload")
            return None
        
        logger.info(f"Uploading {len(nodes)} nodes to Weaviate collection '{self.collection_name}'")
        try:
            client = create_weaviate_client(
                host=self.instance_config.get("host"),
                port=self.instance_config.get("port"),
                grpc_port=self.instance_config.get("grpc_port")
            )
            
            # Create collection if it doesn't exist
            create_llamaindex_weaviate_collection(client, self.collection_name)
            
            # Upload nodes
            ids = upload_data_to_weaviate(client, nodes, self.collection_name)
            
            # Close client connection
            client.close()
            
            logger.info(f"Successfully uploaded {len(ids)} nodes to Weaviate")
            return ids
        except Exception as e:
            logger.error(f"Error uploading to Weaviate: {str(e)}")
            return None

    def cleanup(self):
        """
        Clean up all contents of the destination directory.
        """
        logger.info(f"Cleaning up all contents in {self.destination_directory}")
        try:
            # Remove all files and directories in the destination directory
            for item in os.listdir(self.destination_directory):
                path = os.path.join(self.destination_directory, item)
                if os.path.isdir(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
                logger.info(f"Removed {path}")
            return True
        except Exception as e:
            logger.error(f"Error during cleanup: {str(e)}")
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
            logger.error("Failed to fetch documents. Stopping pipeline.")
            return False
        
        # Step 2: Process documents
        nodes = self.process_documents()
        if nodes is None:
            logger.error("Failed to process documents. Stopping pipeline.")
            return False
        
        # Step 3: Upload to Weaviate
        ids = self.upload_to_weaviate(nodes)
        if ids is None:
            logger.error("Failed to upload to Weaviate. Stopping pipeline.")
            return False
        
        # Step 4: Cleanup
        if not self.cleanup():
            logger.warning("Failed to clean up files, but indexing was successful.")
        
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
        logger.error("Pipeline execution failed")
    
    return success


if __name__ == "__main__":
    main()