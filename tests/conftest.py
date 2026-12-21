import pytest

from fakes import FakeCaptionClient, FakeMetadataClient
from youtube_notes import cli
from youtube_notes.ingest.service import IngestService
from youtube_notes.ingest.store import TranscriptStore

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


@pytest.fixture
def use_service(monkeypatch, make_service):
    def install(**kwargs) -> IngestService:
        service = make_service(**kwargs)
        monkeypatch.setattr(cli, "service_factory", lambda: service)
        return service

    return install
