from youtube_notes.notes.markdown import format_time
from youtube_notes.notes.models import StudyPack


def _line(text: str) -> str:
    return " ".join(text.split())


def _question(text: str) -> str:
    return _line(text).replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


def _link(pack: StudyPack, start: float) -> str:
    return f"[{format_time(start)}](https://youtu.be/{pack.video_id}?t={int(start)})"


def render_recall(pack: StudyPack) -> str:
    blocks = [
        f"# {_line(pack.title)}",
        f"[{pack.source_url}]({pack.source_url})",
        "## Flashcards",
        "\n".join(
            f"{i}. {_question(c.prompt)} {_link(pack, c.start)}"
            for i, c in enumerate(pack.flashcards, 1)
        ),
        "## Quiz",
    ]
    for i, q in enumerate(pack.quizzes, 1):
        choices = "\n".join(
            f"- {chr(ord('A') + n)}. {_line(c)}" for n, c in enumerate(q.choices)
        )
        blocks.append(f"{i}. {_question(q.stem)} {_link(pack, q.start)}\n\n{choices}")
    blocks.append("## Answers")
    blocks.append(
        "### Flashcards\n\n"
        + "\n".join(f"{i}. {_line(c.answer)}" for i, c in enumerate(pack.flashcards, 1))
    )
    blocks.append(
        "### Quiz\n\n"
        + "\n".join(
            f"{i}. {chr(ord('A') + q.correct_index)}. "
            f"{_line(q.choices[q.correct_index])} — {_line(q.explanation)}"
            for i, q in enumerate(pack.quizzes, 1)
        )
    )
    return "\n\n".join(blocks) + "\n"
