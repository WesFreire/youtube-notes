import json
import os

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


def pytest_collection_modifyitems(config, items):
    if os.environ.get("YOUTUBE_NOTES_LIVE") == "1":
        return
    skip_live = getattr(pytest.mark, "skip")(reason="live tests require YOUTUBE_NOTES_LIVE=1")
    for item in items:
        if item.get_closest_marker("live"):
            item.add_marker(skip_live)


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def make_service(workdir):
    def build(captions=None, metadata=None) -> IngestService:
        import os

        from youtube_notes.config import load_app_config

        config = load_app_config(workdir, os.environ)
        return IngestService(
            captions=captions or FakeCaptionClient(),
            metadata=metadata or FakeMetadataClient(),
            store=TranscriptStore(config.output_root),
            output_label=config.output_label,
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
        import os

        from youtube_notes.config import load_app_config

        config = load_app_config(workdir, os.environ)
        root = config.output_root
        limits.setdefault("model", "fixture-model")
        limits.setdefault("api_key", "fixture-key")
        limits.setdefault("output_label", config.output_label)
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


def seed_pack(workdir, topics=None, language_code="en", **fields):
    out = workdir / "output" / VIDEO_ID
    out.mkdir(parents=True, exist_ok=True)
    if not (out / "transcript.json").exists():
        (out / "transcript.json").write_text('{"transcript": "fixture"}')
        (out / "metadata.json").write_text('{"metadata": "fixture"}')
        (out / "notes.md").write_text("# Intro to Graphs\n")
    pack = {
        "video_id": VIDEO_ID,
        "title": "Intro to Graphs",
        "source_url": WATCH_URL,
        "language_code": language_code,
        "summary": "A lecture on graphs.",
        "takeaways": ["Graphs model links."],
        "topics": [topic("Graphs", 1.36)] if topics is None else topics,
        **fields,
    }
    (out / "study_pack.json").write_text(json.dumps(pack, indent=2))
    return out


def card(prompt="What is a graph?", start=1.36, answer="Nodes and edges."):
    return {"prompt": prompt, "answer": answer, "start": start}


def quiz(stem="A graph has?", start=1.36, choices=None, correct_index=0, **fields):
    return {
        "stem": stem,
        "choices": ["Nodes and edges", "Only nodes", "Only weights"]
        if choices is None
        else choices,
        "correct_index": correct_index,
        "explanation": fields.get("explanation", "Graphs link nodes with edges."),
        "start": start,
    }


def recall_reply(flashcards=None, quizzes=None, finish_reason="stop"):
    return LlmReply(
        content=json.dumps(
            {
                "flashcards": [card()] if flashcards is None else flashcards,
                "quizzes": [quiz()] if quizzes is None else quizzes,
            }
        ),
        finish_reason=finish_reason,
    )


@pytest.fixture
def make_recall_service(workdir):
    from youtube_notes.recall.service import RecallService
    from youtube_notes.recall.store import RecallStore

    def build(llm, **limits) -> RecallService:
        import os

        from youtube_notes.config import load_app_config

        config = load_app_config(workdir, os.environ)
        root = config.output_root
        limits.setdefault("model", "fixture-model")
        limits.setdefault("api_key", "fixture-key")
        limits.setdefault("output_label", config.output_label)
        return RecallService(
            llm_factory=lambda: llm,
            store=RecallStore(root, TranscriptStore(root)),
            **limits,
        )

    return build


@pytest.fixture
def use_recall_service(monkeypatch, make_recall_service):
    def install(llm):
        service = make_recall_service(llm)
        monkeypatch.setattr(cli, "recall_service_factory", lambda: service)
        return service

    return install


def seed_recall_pack(workdir, topics=None, flashcards=None, quizzes=None, **fields):
    return seed_pack(
        workdir,
        topics=topics,
        flashcards=[card()] if flashcards is None else flashcards,
        quizzes=[quiz()] if quizzes is None else quizzes,
        **fields,
    )


def pdf_text(path) -> str:
    from pypdf import PdfReader

    return "\n".join(page.extract_text() for page in PdfReader(path).pages)


@pytest.fixture
def make_export_service(workdir):
    from youtube_notes.export.service import ExportService
    from youtube_notes.export.store import ExportStore

    def build() -> ExportService:
        import os

        from youtube_notes.config import load_app_config

        config = load_app_config(workdir, os.environ)
        root = config.output_root
        return ExportService(
            store=ExportStore(root, TranscriptStore(root)),
            output_label=config.output_label,
        )

    return build


@pytest.fixture
def use_export_service(monkeypatch, make_export_service):
    def install():
        service = make_export_service()
        monkeypatch.setattr(cli, "export_service_factory", lambda: service)
        return service

    return install


@pytest.fixture
def use_service(monkeypatch, make_service):
    def install(**kwargs) -> IngestService:
        service = make_service(**kwargs)
        monkeypatch.setattr(cli, "service_factory", lambda: service)
        return service

    return install
