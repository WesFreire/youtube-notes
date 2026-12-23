from dataclasses import dataclass
from typing import Callable

from youtube_notes.ingest.urls import InvalidVideoUrl, parse_video_id
from youtube_notes.notes.llm import LlmClient
from youtube_notes.notes.models import RecallBatch, StudyPack
from youtube_notes.notes.prompts import parse_reply
from youtube_notes.recall.markdown import render_recall
from youtube_notes.recall.prompts import check_batch, recall_messages
from youtube_notes.recall.store import RecallStore

RECALL_FAILED = "Recall generation failed"


@dataclass
class RecallResult:
    ok: bool
    output_path: str | None = None
    error_message: str | None = None


class RecallService:
    def __init__(self, llm_factory: Callable[[], LlmClient], store: RecallStore) -> None:
        self.llm_factory = llm_factory
        self.store = store

    def run(self, url: str, force: bool) -> RecallResult:
        try:
            video_id = parse_video_id(url)
        except InvalidVideoUrl:
            return RecallResult(ok=False, error_message="Invalid YouTube video URL")
        try:
            return self._run(video_id, force)
        except Exception:
            return RecallResult(ok=False, error_message=RECALL_FAILED)

    def _run(self, video_id: str, force: bool) -> RecallResult:
        path = self.store.pack_path(video_id)
        with self.store.transcripts.lock(video_id):
            pack_bytes = path.read_bytes()
        pack = StudyPack.model_validate_json(pack_bytes)
        llm = self.llm_factory()
        batch = parse_reply(
            llm.complete(recall_messages(pack.topics, pack.language_code)), RecallBatch
        )
        check_batch(batch, pack.topics)
        pack = pack.model_copy(
            update={
                "flashcards": sorted(batch.flashcards, key=lambda c: c.start),
                "quizzes": sorted(batch.quizzes, key=lambda q: q.start),
            }
        )
        self.store.publish(pack, render_recall(pack), force, pack_bytes)
        return RecallResult(ok=True, output_path=f"./output/{video_id}/recall.md")
