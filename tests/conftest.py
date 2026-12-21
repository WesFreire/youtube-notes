import json

import pytest

from fakes import DEFAULT_SNIPPETS, FakeCaptionClient, FakeMetadataClient
from youtube_notes import cli
from youtube_notes.ingest.models import MetadataDocument, TranscriptDocument
from youtube_notes.ingest.service import IngestService
from youtube_notes.ingest.store import TranscriptStore
from youtube_notes.notes.llm import LlmReply
from youtube_notes.notes.service import NotesService
from youtube_notes.notes.store import NotesStore

VIDEO_ID = "dQw4w9WgXcQ"
WATCH_URL = f"https://www.youtube.com/watch?v={VIDEO_ID}"


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def make_service(workdir):
    def build(captions=None, metadata=None) -> IngestService:
        return IngestService(
            captions=captions or FakeCaptionClient(),
            metadata=metadata or FakeMetadataClient(),
            store=TranscriptStore(workdir / "output"),
        )

    return build


def seed_ingest(workdir, snippets=None, language_code="en"):
    out = workdir / "output" / VIDEO_ID
    out.mkdir(parents=True)
    transcript = TranscriptDocument(
        video_id=VIDEO_ID,
        language="English",
        language_code=language_code,
        is_generated=False,
        snippets=DEFAULT_SNIPPETS if snippets is None else snippets,
    )
    metadata = MetadataDocument(
        video_id=VIDEO_ID,
        source_url=WATCH_URL,
        title="Intro to Graphs",
        channel="CS Lectures",
    )
    (out / "transcript.json").write_text(transcript.model_dump_json(indent=2))
    (out / "metadata.json").write_text(metadata.model_dump_json(indent=2))
    return out


def topic(title="Graphs", start=1.36, **fields):
    return {
        "title": title,
        "start": start,
        "explanation": fields.get("explanation", f"About {title}."),
        "subtopics": fields.get("subtopics", []),
        "definitions": fields.get("definitions", []),
        "key_concepts": fields.get("key_concepts", []),
        "examples": fields.get("examples", []),
    }


def topics_reply(*topics):
    return LlmReply(content=json.dumps({"topics": list(topics)}), finish_reason="stop")


def summary_reply(summary="A lecture on graphs.", takeaways=("Graphs model links.",)):
    return LlmReply(
        content=json.dumps({"summary": summary, "takeaways": list(takeaways)}),
        finish_reason="stop",
    )


@pytest.fixture
def make_notes_service(workdir):
    def build(llm, **limits) -> NotesService:
        root = workdir / "output"
        return NotesService(
            llm_factory=lambda: llm,
            store=NotesStore(root, TranscriptStore(root)),
            **limits,
        )

    return build


@pytest.fixture
def use_notes_service(monkeypatch, make_notes_service):
    def install(llm) -> NotesService:
        service = make_notes_service(llm)
        monkeypatch.setattr(cli, "notes_service_factory", lambda: service)
        return service

    return install


@pytest.fixture
def use_service(monkeypatch, make_service):
    def install(**kwargs) -> IngestService:
        service = make_service(**kwargs)
        monkeypatch.setattr(cli, "service_factory", lambda: service)
        return service

    return install
