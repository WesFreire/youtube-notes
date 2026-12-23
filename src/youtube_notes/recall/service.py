from dataclasses import dataclass, field
from typing import Callable

from youtube_notes.ingest.store import OutputExists
from youtube_notes.ingest.urls import InvalidVideoUrl, parse_video_id
from youtube_notes.notes.llm import LlmClient, LlmError
from youtube_notes.notes.models import (
    Flashcard,
    QuizItem,
    RecallBatch,
    StudyPack,
    Topic,
)
from youtube_notes.notes.prompts import InvalidReply, parse_reply, retry_messages
from youtube_notes.notes.settings import MissingSetting
from youtube_notes.recall.batches import RECALL_CHARS, batch_topics
from youtube_notes.recall.markdown import render_recall
from youtube_notes.recall.prompts import check_batch, recall_messages
from youtube_notes.recall.store import RecallStore

RECALL_FAILED = "Recall generation failed"


class InvalidRecallItems(Exception):
    pass


class NoStudyPack(Exception):
    pass


class InvalidStudyPack(Exception):
    pass


@dataclass
class RecallResult:
    ok: bool
    output_path: str | None = None
    error_message: str | None = None
    warnings: list[str] = field(default_factory=list)


class RecallService:
    def __init__(
        self,
        llm_factory: Callable[[], LlmClient],
        store: RecallStore,
        batch_limit: int = RECALL_CHARS,
        model: str | None = None,
        api_key: str | None = None,
        output_label: str = "./output",
    ) -> None:
        self.llm_factory = llm_factory
        self.store = store
        self.batch_limit = batch_limit
        self.model = model
        self.api_key = api_key
        self.output_label = output_label

    def run(self, url: str, force: bool) -> RecallResult:
        try:
            video_id = parse_video_id(url)
        except InvalidVideoUrl:
            return RecallResult(ok=False, error_message="Invalid YouTube video URL")
        try:
            return self._run(video_id, url, force)
        except NoStudyPack:
            message = (
                f"No study notes found for video {video_id}; "
                f"run youtube-notes notes {url} first"
            )
            return RecallResult(ok=False, error_message=message)
        except InvalidStudyPack:
            message = (
                f"Study notes for video {video_id} are invalid; "
                f"run youtube-notes notes {url} --refresh"
            )
            return RecallResult(ok=False, error_message=message)
        except OutputExists:
            message = (
                f"Recall items already exist: {self.output_label}/{video_id}/recall.md "
                "(pass --force to overwrite)"
            )
            return RecallResult(ok=False, error_message=message)
        except InvalidRecallItems:
            message = f"The model returned invalid recall items for video {video_id}"
            return RecallResult(ok=False, error_message=message)
        except MissingSetting as error:
            return RecallResult(ok=False, error_message=str(error))
        except LlmError as error:
            return RecallResult(ok=False, error_message=error.message)
        except Exception:
            return RecallResult(ok=False, error_message=RECALL_FAILED)

    def _ask(self, llm: LlmClient, topics: list[Topic], language: str) -> RecallBatch:
        messages = recall_messages(topics, language)
        for attempt in range(2):
            reply = llm.complete(messages)
            try:
                batch = parse_reply(reply, RecallBatch)
                check_batch(batch, topics)
                return batch
            except InvalidReply as error:
                if attempt == 1:
                    raise InvalidRecallItems() from error
                messages = retry_messages(messages, reply, str(error))

    def _read(self, video_id: str) -> tuple[StudyPack, bytes]:
        path = self.store.pack_path(video_id)
        if not path.is_file():
            raise NoStudyPack()
        with self.store.transcripts.lock(video_id):
            if not path.is_file():
                raise NoStudyPack()
            try:
                pack_bytes = path.read_bytes()
                pack = StudyPack.model_validate_json(pack_bytes)
            except (OSError, ValueError) as error:
                raise InvalidStudyPack() from error
        return pack, pack_bytes

    def _run(self, video_id: str, url: str, force: bool) -> RecallResult:
        pack, pack_bytes = self._read(video_id)
        if not self.model:
            raise MissingSetting("Set YOUTUBE_NOTES_MODEL to the model name")
        if not force and self._cache_hit(pack):
            recall_path = self.store.output_root / video_id / "recall.md"
            if not recall_path.is_file():
                self.store.write_markdown(video_id, render_recall(pack))
            return RecallResult(
                ok=True, output_path=f"{self.output_label}/{video_id}/recall.md"
            )
        replace = force or self.store.recall_exists(video_id)
        if not self.api_key:
            raise MissingSetting(
                "Set OPENAI_API_KEY (any value for local servers such as Ollama)"
            )
        llm = self.llm_factory()
        flashcards: list[Flashcard] = []
        quizzes: list[QuizItem] = []
        for topics in batch_topics(pack.topics, self.batch_limit):
            batch = self._ask(llm, topics, pack.language_code)
            flashcards += batch.flashcards
            quizzes += batch.quizzes
        merged = RecallBatch(
            flashcards=sorted(flashcards, key=lambda c: c.start),
            quizzes=sorted(quizzes, key=lambda q: q.start),
        )
        check_batch(merged, pack.topics)
        pack = pack.model_copy(
            update={
                "flashcards": merged.flashcards,
                "quizzes": merged.quizzes,
                "recall_model": self.model,
            }
        )
        warnings = []
        if self.store.publish(pack, render_recall(pack), replace, pack_bytes):
            warnings.append(
                f"Warning: removed PDF for {video_id}; "
                f"run youtube-notes export {url} to regenerate"
            )
        return RecallResult(
            ok=True,
            output_path=f"{self.output_label}/{video_id}/recall.md",
            warnings=warnings,
        )

    def _cache_hit(self, pack: StudyPack) -> bool:
        return bool(
            pack.flashcards
            and pack.quizzes
            and pack.recall_model is not None
            and pack.recall_model == self.model
        )
