import json
from dataclasses import dataclass, field
from typing import Callable

from youtube_notes.ingest.models import MetadataDocument, Snippet, TranscriptDocument
from youtube_notes.ingest.store import OutputExists, load_metadata, load_transcript
from youtube_notes.ingest.urls import InvalidVideoUrl, parse_video_id
from youtube_notes.notes.chunks import CHUNK_CHARS, chunk_snippets
from youtube_notes.notes.llm import LlmClient, LlmError
from youtube_notes.notes.markdown import render_markdown
from youtube_notes.notes.models import ChunkNotes, PackSummary, StudyPack, Topic
from youtube_notes.notes.prompts import (
    InvalidReply,
    parse_reply,
    retry_messages,
    summary_items,
    summary_messages,
    topics_messages,
)
from youtube_notes.notes.settings import MissingSetting
from youtube_notes.notes.store import NotesStore

NOTES_FAILED = "Note generation failed"
SUMMARY_CHARS = 12000


class InvalidStudyNotes(Exception):
    pass


class InvalidPack(Exception):
    pass


class NoTranscript(Exception):
    pass


class InvalidStoredFiles(Exception):
    pass


@dataclass
class NotesResult:
    ok: bool
    output_path: str | None = None
    error_message: str | None = None
    warnings: list[str] = field(default_factory=list)


def check_starts(notes: ChunkNotes, snippets: list[Snippet]) -> None:
    starts = {snippet.start for snippet in snippets}
    for topic in notes.topics:
        if topic.start not in starts:
            raise InvalidReply(
                f"topic {topic.title!r} has start {topic.start!r}, "
                "which is not one of the bracketed values"
            )


def batch_items(items: list[dict], limit: int) -> list[list[dict]]:
    batches: list[list[dict]] = []
    current: list[dict] = []
    size = 0
    for item in items:
        cost = len(json.dumps(item, ensure_ascii=False)) + 2
        if len(current) >= 2 and size + cost > limit:
            batches.append(current)
            current, size = [], 0
        current.append(item)
        size += cost
    if current:
        batches.append(current)
    return batches


class NotesService:
    def __init__(
        self,
        llm_factory: Callable[[], LlmClient],
        store: NotesStore,
        chunk_limit: int = CHUNK_CHARS,
        summary_limit: int = SUMMARY_CHARS,
        model: str | None = None,
        api_key: str | None = None,
        output_label: str = "./output",
    ) -> None:
        self.llm_factory = llm_factory
        self.store = store
        self.chunk_limit = chunk_limit
        self.summary_limit = summary_limit
        self.model = model
        self.api_key = api_key
        self.output_label = output_label

    def _read(
        self, video_id: str
    ) -> tuple[TranscriptDocument, MetadataDocument, bytes]:
        directory = self.store.output_root / video_id
        transcript_path = directory / "transcript.json"
        if not transcript_path.is_file():
            raise NoTranscript()
        with self.store.transcripts.lock(video_id):
            if not transcript_path.is_file():
                raise NoTranscript()
            try:
                transcript_bytes = transcript_path.read_bytes()
                transcript = load_transcript(transcript_path)
                metadata = load_metadata(directory / "metadata.json")
            except (OSError, ValueError) as error:
                raise InvalidStoredFiles() from error
        if not transcript.snippets:
            raise InvalidStoredFiles()
        return transcript, metadata, transcript_bytes

    def _ask(self, llm: LlmClient, messages: list[dict[str, str]], model, check=None):
        for attempt in range(2):
            reply = llm.complete(messages)
            try:
                result = parse_reply(reply, model)
                if check:
                    check(result)
                return result
            except InvalidReply as error:
                if attempt == 1:
                    raise InvalidStudyNotes() from error
                messages = retry_messages(messages, reply, str(error))

    def _summarize(self, llm: LlmClient, topics: list[Topic], language: str) -> PackSummary:
        items = summary_items(topics)
        while True:
            batches = batch_items(items, self.summary_limit)
            partials = [
                self._ask(llm, summary_messages(batch, language), PackSummary)
                for batch in batches
            ]
            if len(partials) == 1:
                return partials[0]
            items = [p.model_dump() for p in partials]

    def run(self, url: str, force: bool) -> NotesResult:
        try:
            video_id = parse_video_id(url)
        except InvalidVideoUrl:
            return NotesResult(ok=False, error_message="Invalid YouTube video URL")
        try:
            return self._run(video_id, url, force)
        except InvalidStudyNotes:
            message = f"The model returned invalid study notes for video {video_id}"
            return NotesResult(ok=False, error_message=message)
        except InvalidPack:
            message = (
                f"Study notes for video {video_id} are invalid; "
                f"run youtube-notes notes {url} --refresh"
            )
            return NotesResult(ok=False, error_message=message)
        except OutputExists:
            message = (
                f"Study notes already exist: {self.output_label}/{video_id}/study_pack.json "
                "(pass --force to overwrite)"
            )
            return NotesResult(ok=False, error_message=message)
        except NoTranscript:
            message = (
                f"No transcript found for video {video_id}; "
                f"run youtube-notes ingest {url} first"
            )
            return NotesResult(ok=False, error_message=message)
        except InvalidStoredFiles:
            message = (
                f"Stored files for video {video_id} are invalid; "
                f"run youtube-notes ingest {url} --force"
            )
            return NotesResult(ok=False, error_message=message)
        except (MissingSetting, LlmError) as error:
            message = error.message if isinstance(error, LlmError) else str(error)
            return NotesResult(ok=False, error_message=message)
        except Exception:
            return NotesResult(ok=False, error_message=NOTES_FAILED)

    def _run(self, video_id: str, url: str, force: bool) -> NotesResult:
        if not self.model:
            raise MissingSetting("Set YOUTUBE_NOTES_MODEL to the model name")
        transcript, metadata, transcript_bytes = self._read(video_id)
        replace = force
        if not force and self.store.pack_exists(video_id):
            pack = self._load_pack(video_id)
            if pack is None or not pack.topics:
                raise InvalidPack()
            hit = self._matching_pack(pack, transcript.language_code)
            if hit is not None:
                notes_path = self.store.output_root / video_id / "notes.md"
                if not notes_path.is_file():
                    self.store.write_markdown(video_id, render_markdown(hit))
                return NotesResult(
                    ok=True,
                    output_path=f"{self.output_label}/{video_id}/notes.md",
                )
            replace = True
        if not self.api_key:
            raise MissingSetting(
                "Set OPENAI_API_KEY (any value for local servers such as Ollama)"
            )
        language = transcript.language_code

        llm = self.llm_factory()
        topics: list[Topic] = []
        for chunk in chunk_snippets(transcript.snippets, self.chunk_limit):
            notes = self._ask(
                llm,
                topics_messages(chunk, language),
                ChunkNotes,
                lambda n, chunk=chunk: check_starts(n, chunk),
            )
            topics += notes.topics
        topics.sort(key=lambda t: t.start)
        summary = self._summarize(llm, topics, language)
        pack = StudyPack(
            video_id=metadata.video_id,
            title=metadata.title,
            source_url=metadata.source_url,
            language_code=language,
            summary=summary.summary,
            takeaways=summary.takeaways,
            topics=topics,
            model=self.model,
        )
        warnings = []
        dropped_recall, dropped_pdf = self.store.publish(
            pack, render_markdown(pack), replace, transcript_bytes
        )
        if dropped_recall:
            warnings.append(
                f"Warning: removed recall items for {video_id}; "
                f"run youtube-notes recall {url} to regenerate"
            )
        if dropped_pdf:
            warnings.append(
                f"Warning: removed PDF for {video_id}; "
                f"run youtube-notes export {url} to regenerate"
            )
        return NotesResult(
            ok=True,
            output_path=f"{self.output_label}/{video_id}/notes.md",
            warnings=warnings,
        )

    def _load_pack(self, video_id: str) -> StudyPack | None:
        path = self.store.output_root / video_id / "study_pack.json"
        try:
            return StudyPack.model_validate_json(path.read_text())
        except (OSError, ValueError):
            return None

    def _matching_pack(self, pack: StudyPack, language_code: str) -> StudyPack | None:
        if pack.model is None or pack.model != self.model:
            return None
        if pack.language_code != language_code:
            return None
        return pack

