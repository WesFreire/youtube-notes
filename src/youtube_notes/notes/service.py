from dataclasses import dataclass
from typing import Callable

from youtube_notes.ingest.models import Snippet
from youtube_notes.ingest.store import load_metadata, load_transcript
from youtube_notes.ingest.urls import parse_video_id
from youtube_notes.notes.llm import LlmClient
from youtube_notes.notes.markdown import render_markdown
from youtube_notes.notes.models import ChunkNotes, PackSummary, StudyPack
from youtube_notes.notes.prompts import (
    InvalidReply,
    parse_reply,
    summary_messages,
    topics_messages,
)
from youtube_notes.notes.store import NotesStore

NOTES_FAILED = "Note generation failed"


@dataclass
class NotesResult:
    ok: bool
    output_path: str | None = None
    error_message: str | None = None


def check_starts(notes: ChunkNotes, snippets: list[Snippet]) -> None:
    starts = {snippet.start for snippet in snippets}
    for topic in notes.topics:
        if topic.start not in starts:
            raise InvalidReply(
                f"topic {topic.title!r} has start {topic.start!r}, "
                "which is not one of the bracketed values"
            )


class NotesService:
    def __init__(self, llm_factory: Callable[[], LlmClient], store: NotesStore) -> None:
        self.llm_factory = llm_factory
        self.store = store

    def run(self, url: str, force: bool) -> NotesResult:
        try:
            return self._run(url, force)
        except Exception:
            return NotesResult(ok=False, error_message=NOTES_FAILED)

    def _run(self, url: str, force: bool) -> NotesResult:
        video_id = parse_video_id(url)
        directory = self.store.output_root / video_id
        transcript = load_transcript(directory / "transcript.json")
        metadata = load_metadata(directory / "metadata.json")
        language = transcript.language_code

        llm = self.llm_factory()
        snippets = transcript.snippets
        chunk = parse_reply(llm.complete(topics_messages(snippets, language)), ChunkNotes)
        check_starts(chunk, snippets)
        topics = sorted(chunk.topics, key=lambda t: t.start)
        summary = parse_reply(
            llm.complete(summary_messages(topics, language)), PackSummary
        )
        pack = StudyPack(
            video_id=metadata.video_id,
            title=metadata.title,
            source_url=metadata.source_url,
            language_code=language,
            summary=summary.summary,
            takeaways=summary.takeaways,
            topics=topics,
        )
        self.store.publish(pack, render_markdown(pack))
        return NotesResult(ok=True, output_path=f"./output/{video_id}/notes.md")
