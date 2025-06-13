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
from src.custom_metadata_extractors import SectionSlugExtractor

def create_nodes(expected_section_count: int, knowledge_type: str):
    # Each text file in the directory would correspond to one Specialty

    datasource = "../datasource/knowledge.txt"
    with open(datasource, "r") as file:
        knowledge = file.read()

    main_chunks = []

    if knowledge_type == "ebook":
        chapter_pattern = re.compile(r"<chapter>\s*<content>(.*?)</content>\s*</chapter>", re.DOTALL)
        matches = chapter_pattern.findall(knowledge)
        main_chunks = [match.strip() for match in matches if match.strip()]

    elif knowledge_type == "articles":
        pattern = re.compile(
            r'<article>\s*<slug>(.*?)</slug>\s*<content>(.*?)</content>\s*</article>',
            re.DOTALL
        )
        matches = pattern.findall(knowledge)

        for slug, content in matches:
            main_chunks.append(f"# articles/{slug.strip()}\n\n{content.strip()}")
    
    else:
        raise ValueError(f"Unsupported knowledge type: {knowledge_type}")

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
        expected_section_count=67,
        knowledge_type="articles"
    )
    write_nodes_to_file(nodes, "../datasource/nodes_content.txt")