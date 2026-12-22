from youtube_notes.notes.models import StudyPack


def format_time(start: float) -> str:
    seconds = int(start)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def _line(text: str) -> str:
    return " ".join(text.split())


def _heading_title(text: str) -> str:
    return _line(text).replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


def _list(label: str, items: list[str]) -> list[str]:
    if not items:
        return []
    return [f"**{label}**\n\n" + "\n".join(f"- {item}" for item in items)]


def render_markdown(pack: StudyPack) -> str:
    blocks = [
        f"# {_line(pack.title)}",
        f"[{pack.source_url}]({pack.source_url})",
        f"## Summary\n\n{pack.summary}",
        "## Key Takeaways\n\n" + "\n".join(f"- {_line(t)}" for t in pack.takeaways),
    ]
    for topic in pack.topics:
        link = f"https://youtu.be/{pack.video_id}?t={int(topic.start)}"
        blocks.append(
            f"## {_heading_title(topic.title)} [{format_time(topic.start)}]({link})"
        )
        blocks.append(topic.explanation)
        for sub in topic.subtopics:
            blocks.append(f"### {_line(sub.title)}")
            blocks.append(sub.explanation)
        blocks += _list(
            "Definitions",
            [f"**{_line(d.term)}**: {_line(d.definition)}" for d in topic.definitions],
        )
        blocks += _list("Key concepts", [_line(c) for c in topic.key_concepts])
        blocks += _list("Examples", [_line(e) for e in topic.examples])
    return "\n\n".join(blocks) + "\n"
