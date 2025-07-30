from typing import Annotated
from dataclasses import dataclass, asdict
from typing_extensions import TypedDict
from operator import add
from typing import List


# custom exception class
class RetryFailureError(Exception):
    """Custom exception for retry failures."""


@dataclass
class message_item:
    type: str
    content: dict[str, str]

    def to_dict(self):
        return asdict(self)


class State(TypedDict): 
    messages: Annotated[list[message_item], add]
    NQContextGetterInput: dict 
    QEContextGetterInput: dict
    HYDEContextGetterInput: dict
    context_nodes: Annotated[List[dict], add]
    trace: dict  # Add trace for logging
