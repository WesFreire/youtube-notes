import json

from youtube_notes.notes.models import Topic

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
