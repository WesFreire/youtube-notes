import json
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from youtube_notes.ingest.models import Snippet
from youtube_notes.notes.llm import LlmReply
from youtube_notes.notes.models import Topic

T = TypeVar("T", bound=BaseModel)

_TOPICS_SHAPE = (
    '{"topics": [{"title": str, "start": number, "explanation": str, '
    '"subtopics": [{"title": str, "explanation": str}], '
    '"definitions": [{"term": str, "definition": str}], '
    '"key_concepts": [str], "examples": [str]}]}'
)
_SUMMARY_SHAPE = '{"summary": str, "takeaways": [str]}'


class InvalidReply(Exception):
    pass


def _system(shape: str, language_code: str) -> dict[str, str]:
    return {
        "role": "system",
        "content": (
            "You turn lecture transcripts into study notes. "
            f"Reply with only JSON of this shape: {shape}. "
            f"Write every field in the language with code `{language_code}`."
        ),
    }


def topics_messages(chunk: list[Snippet], language_code: str) -> list[dict[str, str]]:
    lines = "\n".join(f"[{snippet.start!r}] {snippet.text}" for snippet in chunk)
    return [
        _system(_TOPICS_SHAPE, language_code),
        {
            "role": "user",
            "content": (
                "Organize this transcript into topics. Each topic `start` must be "
                "copied exactly from one of the bracketed values.\n\n" + lines
            ),
        },
    ]


def summary_items(topics: list[Topic]) -> list[dict]:
    return [{"title": t.title, "explanation": t.explanation} for t in topics]


def summary_messages(items: list[dict], language_code: str) -> list[dict[str, str]]:
    return [
        _system(_SUMMARY_SHAPE, language_code),
        {
            "role": "user",
            "content": "Write a summary and key takeaways for these notes:\n\n"
            + json.dumps(items, ensure_ascii=False),
        },
    ]


def retry_messages(
    previous: list[dict[str, str]], reply: LlmReply, error: str
) -> list[dict[str, str]]:
    return previous + [
        {"role": "assistant", "content": reply.content},
        {
            "role": "user",
            "content": f"Your reply was invalid: {error}. "
            "Reply again with only the corrected JSON.",
        },
    ]


def parse_reply(reply: LlmReply, model: type[T]) -> T:
    if reply.finish_reason == "length":
        raise InvalidReply("the reply was cut off by the token limit")
    text = reply.content.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text[3:-3]
        text = text.split("\n", 1)[1] if "\n" in text else ""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise InvalidReply(f"the reply is not JSON: {e}") from e
    try:
        return model.model_validate(data)
    except ValidationError as e:
        raise InvalidReply(str(e)) from e
