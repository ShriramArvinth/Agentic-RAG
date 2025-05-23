from llama_index.core.readers.json import JSONReader
from llama_index.core.schema import Document
import re
import json
from llama_index.core.node_parser import (
    SemanticSplitterNodeParser
)
from llama_index.core import Settings
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core.ingestion import IngestionPipeline

def divide_knowledge_into_sections(knowledge, regex_pattern):
    """
    Divides the knowledge into main_chunks based on the provided regex pattern.

    Args:
        knowledge (str): The knowledge string to be divided.
        regex_pattern (str): The regex pattern used for splitting the knowledge.

    Returns:
        list: A list of main_chunks obtained from the knowledge.
    """
    import re

    # Use re.findall with re.DOTALL to find all matches based on the regex pattern
    matches = re.findall(regex_pattern, knowledge, re.DOTALL)
    
    # If matches are found, return them as main_chunks
    if matches:
        return [match.strip() for match in matches if match.strip()]


def create_nodes(expected_section_count: int, knowledge_type: str):
    # Each text file in the directory would correspond to one Specialty
    datasource = "../datasource/knowledge.txt"
    with open(datasource, "r") as file:
        knowledge = file.read()

    main_chunks = []

    if knowledge_type == "ebook":
        sections = divide_knowledge_into_sections(
            knowledge,
            r'(Section \d+.*?)(?=Section \d|$)',
        )
        main_chunks = sections

    elif knowledge_type == "articles":
        pattern = re.compile(
            r'<article>\s*<slug>(.*?)</slug>\s*<content>(.*?)</content>\s*</article>',
            re.DOTALL
        )
        matches = pattern.findall(knowledge)

        for slug, content in matches:
            main_chunks.append(f"{slug.strip()}\n{content.strip()}")

    assert len(main_chunks) == expected_section_count, f"Expected {expected_section_count} main chunks, but found {len(main_chunks)}"

    documents = []
    for chunk in main_chunks:
        documents.append(
            Document(text = chunk)
        )

    # make sure that the embedding model is persisted in the local system
    embed_model = HuggingFaceEmbedding('../models/pubmedbert-base-embeddings', trust_remote_code=True)
    node_parser = SemanticSplitterNodeParser(
        buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model
    )
    pipeline = IngestionPipeline(
        transformations = [
            node_parser,
            embed_model,
        ]
    )
    nodes = pipeline.run(documents = documents) 
    return nodes


if __name__ == "__main__":
    create_nodes()