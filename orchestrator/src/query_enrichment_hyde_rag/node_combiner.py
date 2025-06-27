from .shared_types import State, message_item 
from typing import Dict, Any, List
from llama_index.core.schema import ImageNode, IndexNode, TextNode, NodeWithScore

def combiner(state: State):
    """
    Gets the contents from all the nodes and prepares the chunk contents to be passed to the final answer node.
    """

    # All node lists (for different contexts) are added as part of the same list in the state. This is taken care of by the add function
    all_nodes: List[dict] = state["context_nodes"]

    # prepare the content of the chunk (chunk + slug)
    formatted_chunks: List[str] = []
    for node in all_nodes:
        slug_list = node.metadata["section_slug"]
        # prepend a # for every slug
        slug_str = ", ".join(map(lambda s: f"# {s}", slug_list))
        content = node.get_content()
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
