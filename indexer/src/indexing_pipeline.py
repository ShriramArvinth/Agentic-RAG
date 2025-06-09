from document_fetch import init_import_structure

init_import_structure()

import os
import shutil
import json
import logging
import sys
import pathlib

from llama_index.core.settings import Settings
from src.document_fetch import download_folder 
from src.chunk_data import create_nodes                    
from src.weaviate_vectorstore import create_weaviate_client, create_llamaindex_weaviate_collection, upload_data_to_weaviate

from error_logger import (
    Error,
    Severity,
    log_error
)



logger = logging.getLogger(__name__)


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s - %(message)s")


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
            pipeline_config: Configuration dictionary loaded from pipeline_config.json
        """
        self.bucket_name = pipeline_config.get("bucket_name")
        self.folder_name = pipeline_config.get("folder_name")
        self.destination_directory = pipeline_config.get("destination_directory")
        self.collection_name = pipeline_config.get("collection_name")
        self.instance_config = pipeline_config.get("instance_config")
        self.knowledge_type = pipeline_config.get("knowledge_type")
        self.expected_section_count = pipeline_config.get("sections_count")
       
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
                    module="IndexingPipeline",
                    code=100,
                    description=f"Failed to download documents from bucket '{self.bucket_name}' and folder '{self.folder_name}'",
                    excpetion=Exception(f"Failed to download documents from bucket '{self.bucket_name}' and folder '{self.folder_name}'"),
                ),
                Severity.ERROR
            )
           
            return False

    def process_documents(self):
        """
        Process the downloaded documents, create nodes, and extract metadata.
        Metadata is logged to a separate file but not added to the nodes.
        
        Returns:
            List of original nodes created from the documents
        """
        
        logger.info(f"Processing documents in {self.destination_directory}")
        
        
        
        try:
            nodes = create_nodes(expected_section_count=self.expected_section_count,
                knowledge_type=self.knowledge_type)
            logger.info(f"Created {len(nodes)} enriched nodes from documents")
            print(f"Nodes: {nodes}")
            return nodes
           
        except Exception as e:
            logger.error(f"Error creating nodes: {e}")
            log_error(  
                Error(
                    module="IndexingPipeline",
                    code=101,
                    description=f"Failed to create enriched nodes from documents in {self.destination_directory}",
                    excpetion=Exception(f"Failed to create enriched nodes from documents in {self.destination_directory}"),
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
            logger.error("No nodes to upload to Weaviate")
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
            
            logger.info(f"Collection '{self.collection_name}' created or already exists")
            
            # Upload nodes
            ids = upload_data_to_weaviate(client, nodes, self.collection_name)
            
            logger.info(f"Uploaded {len(ids)} nodes to Weaviate successfully")
            
            # Close client connection
            client.close()
            logger.info("Weaviate client connection closed successfully")   
            
            
            return ids
        
        except Exception as e:
            logger.error(f"Error uploading nodes to Weaviate: {e}")
            log_error(
                Error(
                    module="IndexingPipeline",
                    code=102,
                    description=f"Failed to upload nodes to Weaviate collection '{self.collection_name}'",
                    excpetion=Exception(f"Failed to upload nodes to Weaviate collection '{self.collection_name}'"),
                ),
                Severity.ERROR
            )
            return None
    
  

    def cleanup(self):
        
        logger.info(f"Cleaning up files in {self.destination_directory}")
        
        try:
            
            
            
            for item in os.listdir(self.destination_directory):
                path = os.path.join(self.destination_directory, item)
                if os.path.isdir(path):
                        shutil.rmtree(path)
                else:
                        os.remove(path)
                
            logger.info(f"Cleaned up files in {self.destination_directory}")
            return True
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
            log_error(
                Error(
                    module="IndexingPipeline",
                    code=103,
                    description=f"Failed to clean up files in {self.destination_directory}",
                    excpetion=Exception(f"Failed to clean up files in {self.destination_directory}"),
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
        
        
        if not self.fetch_documents():
            logger.error("Failed to fetch documents, aborting pipeline")
            log_error(
                Error(
                    module="IndexingPipeline",
                    code=104,
                    description=f"Failed to fetch documents from bucket '{self.bucket_name}' and folder '{self.folder_name}'",
                    excpetion=Exception(f"Failed to fetch documents from bucket '{self.bucket_name}' and folder '{self.folder_name}'"),
                ),
                Severity.ERROR
            )
            return False
        
        
        nodes = self.process_documents()
        if nodes is None:
            log_error(
                Error(
                    module="IndexingPipeline",
                    code=105,
                    description=f"Failed to process documents in {self.destination_directory}",
                    excpetion=Exception(f"Failed to process documents in {self.destination_directory}"),
                ),
                Severity.ERROR
            )          
            return False
        
       
        ids = self.upload_to_weaviate(nodes)
        if ids is None:
           
            log_error(
                Error(
                    module="IndexingPipeline",
                    code=106,
                    description=f"Failed to upload nodes to Weaviate collection '{self.collection_name}'",
                    excpetion=Exception(f"Failed to upload nodes to Weaviate collection '{self.collection_name}'"),
                ),
                Severity.ERROR
            )
            return False
        
        
        if not self.cleanup():
           
            log_error(
                Error(
                    module="IndexingPipeline",
                    code=107,
                    description=f"Failed to clean up files in {self.destination_directory}",
                    excpetion=Exception(f"Failed to clean up files in {self.destination_directory}"),
                ),
                Severity.ERROR
            )
            return False
        
        logger.info("Indexing pipeline completed successfully")
        return True


def main():
    """
    Main function to run the indexing pipeline.
    """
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
                module="IndexingPipeline",
                code=108,
                description="Pipeline execution failed",
                excpetion=Exception("Pipeline execution failed"),
            ),
            Severity.ERROR
        )
        sys.exit(1)
    
    return success


if __name__ == "__main__":
    main()