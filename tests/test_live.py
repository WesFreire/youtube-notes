import json
import os
import subprocess
from pathlib import Path

import pytest

from youtube_notes.ingest.captions import YoutubeCaptionClient
from youtube_notes.ingest.metadata import YoutubeOEmbedClient
from youtube_notes.ingest.service import IngestService
from youtube_notes.ingest.store import TranscriptStore

LIVE_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
LIVE_ID = "dQw4w9WgXcQ"


@pytest.mark.parametrize("req", ["REL-36"])
def test_default_pytest_skips_live_marked_tests(req):
    result = subprocess.run(
        ["uv", "run", "pytest", "tests/test_live.py", "-q", "-k", "REL-37"],
        check=False,
        capture_output=True,
        text=True,
        env={k: v for k, v in os.environ.items() if k != "YOUTUBE_NOTES_LIVE"},
    )

    assert result.returncode == 0
    assert "skipped" in result.stdout


@pytest.mark.live
@pytest.mark.parametrize("req", ["REL-37"])
def test_live_ingest_writes_timestamped_transcript(req, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    service = IngestService(
        captions=YoutubeCaptionClient(),
        metadata=YoutubeOEmbedClient(),
        store=TranscriptStore(tmp_path / "output"),
    )

    result = service.run(LIVE_URL, None, False)

    transcript = json.loads(
        (tmp_path / "output" / LIVE_ID / "transcript.json").read_text()
    )
    assert result.ok
    assert transcript["snippets"]
    assert all("start" in snippet and "duration" in snippet for snippet in transcript["snippets"])


@pytest.mark.parametrize("req", ["REL-38"])
def test_default_suite_uses_fake_llm_clients(req):
    notes = Path("tests/test_notes.py").read_text()
    recall = Path("tests/test_recall.py").read_text()
    cli = Path("tests/test_cli.py").read_text()

    assert "FakeLlmClient" in notes
    assert "FakeLlmClient" in recall
    assert "FakeLlmClient" in cli
    assert "YoutubeCaptionClient" not in notes
