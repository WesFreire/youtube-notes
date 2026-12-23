import json

from youtube_notes.notes.models import RecallBatch, Topic
from youtube_notes.notes.prompts import InvalidReply

_RECALL_SHAPE = (
    '{"flashcards": [{"prompt": str, "answer": str, "start": number}], '
    '"quizzes": [{"stem": str, "choices": [str], "correct_index": int, '
    '"explanation": str, "start": number}]}'
)


def recall_messages(topics: list[Topic], language_code: str) -> list[dict[str, str]]:
    return [
        {
            "role": "system",
            "content": (
                "You turn study notes into flashcards and multiple-choice quizzes. "
                f"Reply with only JSON of this shape: {_RECALL_SHAPE}. "
                f"Write every field in the language with code `{language_code}`."
            ),
        },
        {
            "role": "user",
            "content": (
                "Write flashcards and quiz items for these topics. Each item `start` "
                "must be copied exactly from the `start` of the topic it tests. "
                "Give every topic at least one flashcard and at least one quiz item. "
                "Each quiz item needs at least three different choices and the "
                "0-based index of the one correct choice.\n\n"
                + json.dumps(
                    [t.model_dump() for t in topics], ensure_ascii=False, indent=2
                )
            ),
        },
    ]


def check_batch(batch: RecallBatch, topics: list[Topic]) -> None:
    starts = {t.start for t in topics}
    for kind, items in (("flashcard", batch.flashcards), ("quiz item", batch.quizzes)):
        for item in items:
            if item.start not in starts:
                raise InvalidReply(
                    f"{kind} has start {item.start!r}, which is not a topic start"
                )
    for topic in topics:
        if not any(c.start == topic.start for c in batch.flashcards):
            raise InvalidReply(f"topic {topic.title!r} has no flashcard")
        if not any(q.start == topic.start for q in batch.quizzes):
            raise InvalidReply(f"topic {topic.title!r} has no quiz item")
