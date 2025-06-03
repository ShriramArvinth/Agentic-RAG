from typing import Annotated
from dataclasses import dataclass, asdict
from typing_extensions import TypedDict
from operator import add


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
    retriever_results: Annotated[list[message_item], add]
