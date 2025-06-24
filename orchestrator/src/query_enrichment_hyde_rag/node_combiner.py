from .shared_types import State, message_item 
from typing import Dict, Any, List
from llama_index.core.schema import ImageNode, IndexNode, TextNode, NodeWithScore

def deserialize_node_custom(serialized_object: Dict[str, Any]) -> NodeWithScore:
    # reconstruct NodeWithScore from serialized JSON
    score = serialized_object.get("score")
    node_payload = serialized_object.get("node", {})
    metadata = node_payload.get("metadata", {})
    text = metadata.get("text")
    node_json = metadata.get("_node_content")
    node_type = metadata.get("_node_type")
    if node_json is None:
        raise ValueError("Node content not found in metadata dict.")
    if node_type == IndexNode.class_name():
        reconstructed_node = IndexNode.from_json(node_json)
    elif node_type == ImageNode.class_name():
        reconstructed_node = ImageNode.from_json(node_json)
    else:
        reconstructed_node = TextNode.from_json(node_json)
    if text is not None:
        reconstructed_node.set_content(text)
    reconstructed_node.embedding = node_payload.get("embedding")
    return NodeWithScore(node=reconstructed_node, score=score)


def combiner(state: State):
    """
    Gets the contents from all the nodes and prepares the chunk contents to be passed to the final answer node.
    """

    # All node lists (for different contexts) are added as part of the same list in the state. This is taken care of by the add function
    all_nodes: List[dict] = state["context_nodes"]

    # prepare the content of the chunk (chunk + slug)
    formatted_chunks: List[str] = []
    for serialized in all_nodes:
        node_with_score: NodeWithScore = deserialize_node_custom(serialized)
        slug_list = node_with_score.node.metadata["section_slug"]
        # prepend a # for every slug
        slug_str = ", ".join(map(lambda s: f"# {s}", slug_list))
        content = node_with_score.node.get_content()
        chunk_text = f"{slug_str}\n\n{content}"
        formatted_chunks.append(chunk_text)

    return {
        "messages": [
            message_item(
                type="all_chunks",
                content={"chunks": formatted_chunks}
            )
        ]
    }
