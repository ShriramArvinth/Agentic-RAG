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
from custom_metadata_extractors import SectionSlugExtractor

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
        pattern = r"<chapter>\s*<content>(.*?)</content>\s*</chapter>"
        sections = divide_knowledge_into_sections(knowledge, pattern)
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
            SectionSlugExtractor(),
            embed_model,
        ]
    )
    nodes = pipeline.run(documents = documents) 
    return nodes

def write_nodes_to_file(nodes, output_file_path="nodes_content.txt"):
    """
    Writes the content of all nodes to a text file.

    Args:
        nodes (list): A list of nodes, where each node has a 'text' attribute.
        output_file_path (str): The path to the output text file.
    """
    with open(output_file_path, "w", encoding="utf-8") as f:
        for i, node in enumerate(nodes):
            f.write(f"--- Node {i+1} ---\n")
            # write section_slug metadata if available
            slugs = node.metadata.get("section_slug", [])
            f.write(f"section_slug: {slugs}\n")
            f.write(node.get_content())  # Assuming node.text or node.get_content() gives the text
            f.write("\n\n")
    print(f"Successfully wrote {len(nodes)} nodes to {output_file_path}")



if __name__ == "__main__":
    nodes = create_nodes(
        expected_section_count=14,
        knowledge_type="ebook"
    )
    write_nodes_to_file(nodes, "../datasource/nodes_content.txt")