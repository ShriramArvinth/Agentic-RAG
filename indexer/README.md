# Indexer Module

This module provides an automated pipeline for indexing documents into a Weaviate vector database. It is designed to fetch documents from a GCP bucket, process them into nodes, upload them to Weaviate, and clean up temporary files.

## Features
- Download documents from a GCP bucket
- Process and chunk documents into nodes
- Upload nodes to a Weaviate collection
- Clean up temporary files after indexing
- Configurable via a JSON config file
- Logging for all major steps and errors

## Directory Structure
```
indexer/
├── configs/
│   └── pipeline_config.json
├── datasource/
├── models/
├── secrets/
├── src/
│   ├── __init__.py
│   ├── chunk_data.py
│   ├── custom_metadata_extractors.py
│   ├── document_fetch.py
│   ├── indexing_pipeline.py
│   ├── weaviate_check.ipynb
│   └── weaviate_vectorstore.py
├── tests/
├── pyproject.toml
├── README.md
└── uv.lock
```

## Usage

1. **Configure the pipeline**: Edit `configs/pipeline_config.json` to set the GCP blob name, destination directory, Weaviate collection name, and other parameters.
2. **Run the pipeline**:

```bash
python -m src.indexing_pipeline
```

## Main Components

- `IndexingPipeline` class in `src/indexing_pipeline.py`:
  - `fetch_documents()`: Downloads documents from GCP.
  - `process_documents()`: Processes and chunks documents into nodes.
  - `upload_to_weaviate(nodes)`: Uploads nodes to Weaviate.
  - `cleanup()`: Removes temporary files.
  - `run()`: Orchestrates the full pipeline.

## Configuration

The pipeline reads its configuration from `configs/pipeline_config.json`. Example keys:
- `blob_name`: GCP bucket/blob path
- `destination_directory`: Local directory for downloads
- `collection_name`: Weaviate collection name
- `instance_config`: Weaviate connection details
- `knowledge_type`, `sections_count`: Processing options

the knowledge type, sections count were specific to our datasource, those can be removed when indexing other datasources.

## Logging

Logs are output to the console with timestamps and log levels for easy debugging and monitoring.

## Requirements
- Python 3.8+
- Required packages (see `pyproject.toml`)

## License

See project root for license information.
