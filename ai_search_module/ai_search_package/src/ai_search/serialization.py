from typing import Dict, Any
import json
from llama_index.core.schema import (
    BaseNode,
    ImageNode,
    IndexNode,
    TextNode,
    NodeWithScore
)

def serialize_node_custom(nws: NodeWithScore) -> Dict[str, Any]:
    """
    Serializes a NodeWithScore into a dict:
      {
        "score": nws.score,
        "node": { id, embedding, metadata }
      }
    """
    # extract components
    node = nws.node
    score = nws.score
    # build inner node dict
    metadata_payload = node.metadata.copy()
    metadata_payload["text"] = node.get_content()

    node_dict_for_content = node.to_dict()
    node_dict_for_content["embedding"] = None 

    metadata_payload["_node_content"] = json.dumps(node_dict_for_content)
    metadata_payload["_node_type"] = node.class_name()

    node_payload = {
        "id": node.node_id,
        "embedding": node.get_embedding(),
        "metadata": metadata_payload,
    }
    # nest with score
    serialized_object = {"score": score, "node": node_payload}

    return serialized_object