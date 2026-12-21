from dataclasses import dataclass
from typing import Protocol


@dataclass
class LlmReply:
    content: str
    finish_reason: str


class LlmClient(Protocol):
    def complete(self, messages: list[dict[str, str]]) -> LlmReply: ...
