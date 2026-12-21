from youtube_notes.notes.models import StudyPack


def format_time(start: float) -> str:
    seconds = int(start)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def render_markdown(pack: StudyPack) -> str:
    blocks = [
        f"# {pack.title}",
        f"[{pack.source_url}]({pack.source_url})",
        f"## Summary\n\n{pack.summary}",
        "## Key Takeaways\n\n" + "\n".join(f"- {t}" for t in pack.takeaways),
    ]
    for topic in pack.topics:
        link = f"https://youtu.be/{pack.video_id}?t={int(topic.start)}"
        blocks.append(f"## {topic.title} [{format_time(topic.start)}]({link})")
        blocks.append(topic.explanation)
    return "\n\n".join(blocks) + "\n"
