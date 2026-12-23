import json

import pytest

from conftest import VIDEO_ID, WATCH_URL
from youtube_notes.ingest.urls import parse_video_id


@pytest.mark.parametrize(
    "url",
    [
        f"https://www.youtube.com/watch?v={VIDEO_ID}",
        f"https://youtube.com/watch?v={VIDEO_ID}&t=42s",
        f"https://m.youtube.com/watch?feature=share&v={VIDEO_ID}",
        f"https://youtu.be/{VIDEO_ID}",
        f"https://youtu.be/{VIDEO_ID}?si=abc",
        f"https://www.youtube.com/shorts/{VIDEO_ID}",
        f"https://www.youtube.com/embed/{VIDEO_ID}",
        f"https://www.youtube.com/live/{VIDEO_ID}?feature=share",
    ],
)
@pytest.mark.parametrize("req", ["ING-01"])
def test_extracts_video_id_from_supported_url(req, url):
    assert parse_video_id(url) == VIDEO_ID


@pytest.mark.parametrize("req", ["ING-02"])
def test_success_writes_transcript_and_metadata_under_output_video_id(
    req, make_service, workdir
):
    make_service().run(WATCH_URL, None, False)

    out = workdir / "output" / VIDEO_ID
    assert sorted(p.name for p in out.iterdir()) == ["metadata.json", "transcript.json"]


@pytest.mark.parametrize("req", ["ING-04"])
def test_success_stores_parsed_video_id_in_both_files_matching_directory(
    req, make_service, workdir
):
    make_service().run(f"https://youtu.be/{VIDEO_ID}", None, False)

    out = workdir / "output" / VIDEO_ID
    transcript = json.loads((out / "transcript.json").read_text())
    metadata = json.loads((out / "metadata.json").read_text())
    assert transcript["video_id"] == VIDEO_ID
    assert metadata["video_id"] == VIDEO_ID
    assert out.name == VIDEO_ID


@pytest.mark.parametrize("req", ["ING-05"])
def test_success_stores_every_snippet_with_text_start_and_duration(
    req, make_service, workdir
):
    from fakes import FakeCaptionClient
    from youtube_notes.ingest.models import Snippet

    snippets = [
        Snippet(text="first", start=0.0, duration=1.5),
        Snippet(text="second", start=1.5, duration=2.25),
        Snippet(text="third", start=3.75, duration=0.8),
    ]
    make_service(captions=FakeCaptionClient(snippets=snippets)).run(
        WATCH_URL, None, False
    )

    stored = json.loads((workdir / "output" / VIDEO_ID / "transcript.json").read_text())
    assert stored["snippets"] == [
        {"text": "first", "start": 0.0, "duration": 1.5},
        {"text": "second", "start": 1.5, "duration": 2.25},
        {"text": "third", "start": 3.75, "duration": 0.8},
    ]


@pytest.mark.parametrize("req", ["ING-08"])
def test_success_stores_language_fields_on_transcript(req, make_service, workdir):
    from fakes import FakeCaptionClient
    from youtube_notes.ingest.models import CaptionTrack

    tracks = [CaptionTrack(language="German", language_code="de", is_generated=True)]
    make_service(captions=FakeCaptionClient(tracks=tracks)).run(WATCH_URL, None, False)

    stored = json.loads((workdir / "output" / VIDEO_ID / "transcript.json").read_text())
    assert stored["language"] == "German"
    assert stored["language_code"] == "de"
    assert stored["is_generated"] is True


VALID_TRANSCRIPT = {
    "video_id": VIDEO_ID,
    "language": "English",
    "language_code": "en",
    "is_generated": False,
    "snippets": [{"text": "hi", "start": 0.0, "duration": 1.0}],
}


def _without(path: tuple, data: dict) -> dict:
    data = json.loads(json.dumps(data))
    if len(path) == 1:
        del data[path[0]]
    else:
        del data["snippets"][0][path[1]]
    return data


@pytest.mark.parametrize(
    "missing",
    [
        ("video_id",),
        ("language_code",),
        ("is_generated",),
        ("snippets", "text"),
        ("snippets", "start"),
        ("snippets", "duration"),
    ],
    ids=lambda m: ".".join(m),
)
@pytest.mark.parametrize("req", ["ING-22"])
def test_rejects_stored_transcript_missing_required_field(req, missing, tmp_path):
    from pydantic import ValidationError
    from youtube_notes.ingest.store import load_transcript

    path = tmp_path / "transcript.json"
    path.write_text(json.dumps(_without(missing, VALID_TRANSCRIPT)))

    with pytest.raises(ValidationError):
        load_transcript(path)


@pytest.mark.parametrize("req", ["ING-22"])
def test_accepts_complete_stored_transcript(req, tmp_path):
    from youtube_notes.ingest.store import load_transcript

    path = tmp_path / "transcript.json"
    path.write_text(json.dumps(VALID_TRANSCRIPT))

    assert load_transcript(path).snippets[0].duration == 1.0


def _track(code: str, generated: bool = False, name: str | None = None):
    from youtube_notes.ingest.models import CaptionTrack

    return CaptionTrack(language=name or code, language_code=code, is_generated=generated)


def _ingest_with_tracks(make_service, tracks, language=None):
    from fakes import FakeCaptionClient

    captions = FakeCaptionClient(tracks=tracks)
    result = make_service(captions=captions).run(WATCH_URL, language, False)
    return result, captions


@pytest.mark.parametrize("req", ["ING-06"])
def test_default_selects_english_track_when_present(req, make_service, workdir):
    tracks = [_track("de"), _track("en"), _track("ja")]

    _, captions = _ingest_with_tracks(make_service, tracks)

    assert captions.fetched == [(VIDEO_ID, "en", False)]
    stored = json.loads((workdir / "output" / VIDEO_ID / "transcript.json").read_text())
    assert stored["language_code"] == "en"


@pytest.mark.parametrize("req", ["ING-06"])
def test_default_selects_regional_english_when_no_plain_en(req, make_service):
    tracks = [_track("de"), _track("en-GB"), _track("en-US")]

    _, captions = _ingest_with_tracks(make_service, tracks)

    assert captions.fetched == [(VIDEO_ID, "en-GB", False)]


@pytest.mark.parametrize("req", ["ING-06"])
def test_default_selects_first_listed_track_without_english(req, make_service):
    tracks = [_track("pt-BR"), _track("de"), _track("ja")]

    _, captions = _ingest_with_tracks(make_service, tracks)

    assert captions.fetched == [(VIDEO_ID, "pt-BR", False)]


@pytest.mark.parametrize("req", ["ING-07"])
def test_language_option_selects_matching_track(req, make_service, workdir):
    tracks = [_track("en"), _track("de", name="German"), _track("ja")]

    result, captions = _ingest_with_tracks(make_service, tracks, language="de")

    assert result.ok is True
    assert captions.fetched == [(VIDEO_ID, "de", False)]
    stored = json.loads((workdir / "output" / VIDEO_ID / "transcript.json").read_text())
    assert stored["language_code"] == "de"


@pytest.mark.parametrize("generated_first", [True, False])
@pytest.mark.parametrize("req", ["ING-11"])
def test_prefers_manual_track_over_generated(req, generated_first, make_service, workdir):
    pair = [_track("en", generated=True), _track("en", generated=False)]
    tracks = pair if generated_first else pair[::-1]

    _, captions = _ingest_with_tracks(make_service, tracks)

    assert captions.fetched == [(VIDEO_ID, "en", False)]
    stored = json.loads((workdir / "output" / VIDEO_ID / "transcript.json").read_text())
    assert stored["is_generated"] is False


@pytest.mark.parametrize("req", ["ING-11"])
def test_uses_generated_track_when_no_manual_exists(req, make_service):
    tracks = [_track("de"), _track("en", generated=True)]

    _, captions = _ingest_with_tracks(make_service, tracks)

    assert captions.fetched == [(VIDEO_ID, "en", True)]


@pytest.mark.parametrize("req", ["ING-23"])
def test_language_option_miss_fails_and_writes_nothing(req, make_service, workdir):
    tracks = [_track("en"), _track("en", generated=True)]

    result, captions = _ingest_with_tracks(make_service, tracks, language="de")

    assert result.ok is False
    assert result.error_message == (
        f"No transcript available for language de on video {VIDEO_ID}"
    )
    assert captions.fetched == []
    assert not (workdir / "output").exists()


@pytest.mark.parametrize("req", ["ING-09"])
def test_metadata_stores_title_and_channel_from_oembed(req, make_service, workdir):
    from fakes import FakeMetadataClient
    from youtube_notes.ingest.models import VideoMetadata

    meta = VideoMetadata(title="Lecture 4: Dynamic Programming", channel="MIT OCW")
    result = make_service(metadata=FakeMetadataClient(meta)).run(WATCH_URL, None, False)

    stored = json.loads((workdir / "output" / VIDEO_ID / "metadata.json").read_text())
    assert stored["title"] == "Lecture 4: Dynamic Programming"
    assert stored["channel"] == "MIT OCW"
    assert result.warnings == []


@pytest.mark.parametrize(
    "url",
    [WATCH_URL, f"https://youtu.be/{VIDEO_ID}?si=share123"],
)
@pytest.mark.parametrize("req", ["ING-10"])
def test_metadata_stores_source_url_as_passed(req, url, make_service, workdir):
    make_service().run(url, None, False)

    stored = json.loads((workdir / "output" / VIDEO_ID / "metadata.json").read_text())
    assert stored["source_url"] == url


@pytest.mark.parametrize("req", ["ING-25"])
def test_metadata_failure_uses_video_id_and_warns(req, make_service, workdir):
    from fakes import FakeMetadataClient

    result = make_service(metadata=FakeMetadataClient(fail=True)).run(
        WATCH_URL, None, False
    )

    out = workdir / "output" / VIDEO_ID
    stored = json.loads((out / "metadata.json").read_text())
    assert result.ok is True
    assert stored["title"] == VIDEO_ID
    assert stored["channel"] == VIDEO_ID
    assert (out / "transcript.json").is_file()
    assert result.warnings == [
        f"Warning: could not fetch video metadata for {VIDEO_ID}"
    ]


def _documents():
    from youtube_notes.ingest.models import MetadataDocument, TranscriptDocument

    transcript = TranscriptDocument(**VALID_TRANSCRIPT)
    metadata = MetadataDocument(
        video_id=VIDEO_ID, source_url=WATCH_URL, title="New", channel="New"
    )
    return transcript, metadata


def _leftovers(root):
    return sorted(p.name for p in root.iterdir() if p.name.startswith((".tmp-", ".bak-")))


@pytest.mark.parametrize("fail_at", ["write", "validate", "rename"])
@pytest.mark.parametrize("req", ["ING-20"])
def test_failed_write_leaves_no_output_directory(req, fail_at, tmp_path, monkeypatch):
    from pathlib import Path

    from youtube_notes.ingest import store

    def boom(*args, **kwargs):
        raise OSError(fail_at)

    if fail_at == "write":
        original = Path.write_text

        def write_text(self, data, *a, **k):
            if self.name == "metadata.json":
                raise OSError(fail_at)
            return original(self, data, *a, **k)

        monkeypatch.setattr(Path, "write_text", write_text)
    elif fail_at == "validate":
        monkeypatch.setattr(store, "load_transcript", boom)
    else:
        monkeypatch.setattr(Path, "rename", boom)

    root = tmp_path / "output"
    with pytest.raises(OSError):
        store.TranscriptStore(root).write(*_documents(), force=False)

    assert not (root / VIDEO_ID).exists()
    assert _leftovers(root) == []


@pytest.mark.parametrize("req", ["ING-20"])
def test_failed_force_write_restores_previous_output(req, tmp_path, monkeypatch):
    from pathlib import Path

    from youtube_notes.ingest import store

    root = tmp_path / "output"
    old = root / VIDEO_ID
    old.mkdir(parents=True)
    (old / "transcript.json").write_text("old transcript")

    original = Path.rename

    def rename(self, target):
        if self.name.startswith(".tmp-"):
            raise OSError("rename failed")
        return original(self, target)

    monkeypatch.setattr(Path, "rename", rename)

    with pytest.raises(OSError):
        store.TranscriptStore(root).write(*_documents(), force=True)

    assert (old / "transcript.json").read_text() == "old transcript"
    assert _leftovers(root) == []


@pytest.mark.parametrize("req", ["ING-21"])
def test_force_write_leaves_no_backup_after_success(req, tmp_path):
    from youtube_notes.ingest.store import TranscriptStore, load_metadata

    root = tmp_path / "output"
    (root / VIDEO_ID).mkdir(parents=True)
    (root / VIDEO_ID / "metadata.json").write_text("old")

    TranscriptStore(root).write(*_documents(), force=True)

    assert load_metadata(root / VIDEO_ID / "metadata.json").title == "New"
    assert _leftovers(root) == []


@pytest.mark.parametrize("req", ["ING-12"])
def test_store_refuses_destination_created_before_publish(req, tmp_path):
    from youtube_notes.ingest.store import OutputExists, TranscriptStore

    root = tmp_path / "output"
    (root / VIDEO_ID).mkdir(parents=True)
    (root / VIDEO_ID / "metadata.json").write_text("other run")

    with pytest.raises(OutputExists):
        TranscriptStore(root).write(*_documents(), force=False)

    assert (root / VIDEO_ID / "metadata.json").read_text() == "other run"
    assert _leftovers(root) == []


@pytest.mark.parametrize("req", ["ING-20"])
def test_concurrent_write_for_same_video_is_refused(req, tmp_path):
    import fcntl

    from youtube_notes.ingest.store import StoreLocked, TranscriptStore

    root = tmp_path / "output"
    root.mkdir()
    with open(root / f".lock-{VIDEO_ID}", "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        with pytest.raises(StoreLocked):
            TranscriptStore(root).write(*_documents(), force=False)

    assert not (root / VIDEO_ID).exists()


@pytest.mark.parametrize("req", ["ING-04"])
def test_fetched_video_id_mismatch_writes_nothing(req, make_service, workdir):
    from fakes import FakeCaptionClient

    service = make_service(captions=FakeCaptionClient(fetched_video_id="xxxxxxxxxxx"))

    result = service.run(WATCH_URL, None, False)

    assert result.ok is False
    assert not (workdir / "output").exists()


@pytest.mark.parametrize("with_notes", [True, False])
@pytest.mark.parametrize("req", ["PDF-21"])
def test_ingest_force_removes_pdf_and_keeps_notes_warning(req, with_notes, use_service, workdir):
    from typer.testing import CliRunner

    from youtube_notes import cli

    out = workdir / "output" / VIDEO_ID
    out.mkdir(parents=True)
    (out / "transcript.json").write_text("old transcript")
    (out / "study.pdf").write_bytes(b"%PDF old")
    if with_notes:
        (out / "study_pack.json").write_text("old pack")
        (out / "notes.md").write_text("old notes")
    use_service()

    result = CliRunner().invoke(cli.app, ["ingest", WATCH_URL, "--force"])

    assert result.exit_code == 0
    assert result.stderr == (
        f"Warning: removed study notes for {VIDEO_ID}; "
        f"run youtube-notes notes {WATCH_URL} to regenerate\n"
    )
    assert sorted(p.name for p in out.iterdir()) == ["metadata.json", "transcript.json"]


@pytest.mark.parametrize("req", ["REL-01"])
def test_ingest_reuses_valid_saved_transcript(req, make_service, workdir):
    from conftest import seed_ingest
    from fakes import FakeCaptionClient, FakeMetadataClient

    seed_ingest(workdir)
    before_transcript = (workdir / "output" / VIDEO_ID / "transcript.json").read_bytes()
    before_metadata = (workdir / "output" / VIDEO_ID / "metadata.json").read_bytes()
    captions = FakeCaptionClient()
    metadata = FakeMetadataClient()

    result = make_service(captions=captions, metadata=metadata).run(
        WATCH_URL, None, False
    )

    assert result.ok is True
    assert (workdir / "output" / VIDEO_ID / "transcript.json").read_bytes() == before_transcript
    assert (workdir / "output" / VIDEO_ID / "metadata.json").read_bytes() == before_metadata


@pytest.mark.parametrize("req", ["REL-02"])
def test_ingest_cache_hit_prints_directory_and_succeeds(req, make_service, workdir):
    from conftest import seed_ingest

    seed_ingest(workdir)

    result = make_service().run(WATCH_URL, None, False)

    assert result.ok is True
    assert result.output_dir == f"./output/{VIDEO_ID}"
    assert result.error_message is None


@pytest.mark.parametrize("req", ["REL-03"])
def test_ingest_cache_hit_makes_no_youtube_call(req, make_service, workdir):
    from conftest import seed_ingest
    from fakes import FakeCaptionClient, FakeMetadataClient

    seed_ingest(workdir)
    captions = FakeCaptionClient()
    metadata = FakeMetadataClient()

    result = make_service(captions=captions, metadata=metadata).run(
        WATCH_URL, None, False
    )

    assert result.ok is True
    assert captions.listed == []
    assert captions.fetched == []
    assert metadata.fetched == []


@pytest.mark.parametrize("req", ["REL-04"])
def test_language_mismatch_fetches_and_replaces_transcript(req, make_service, workdir):
    from conftest import seed_ingest
    from fakes import FakeCaptionClient
    from youtube_notes.ingest.models import CaptionTrack

    out = seed_ingest(workdir, language_code="en")
    (out / "notes.md").write_text("old notes")
    captions = FakeCaptionClient(
        tracks=[
            CaptionTrack(language="English", language_code="en", is_generated=False),
            CaptionTrack(language="German", language_code="de", is_generated=False),
        ]
    )

    result = make_service(captions=captions).run(WATCH_URL, "de", False)

    stored = json.loads((workdir / "output" / VIDEO_ID / "transcript.json").read_text())
    assert result.ok is True
    assert stored["language_code"] == "de"
    assert captions.fetched == [(VIDEO_ID, "de", False)]
    assert not (out / "notes.md").exists()
    assert result.warnings == [
        f"Warning: removed study notes for {VIDEO_ID}; "
        f"run youtube-notes notes {WATCH_URL} to regenerate"
    ]


@pytest.mark.parametrize("req", ["REL-05"])
def test_refresh_fetches_and_replaces_saved_transcript(req, make_service, workdir):
    from conftest import seed_ingest
    from fakes import FakeCaptionClient
    from youtube_notes.ingest.models import Snippet

    seed_ingest(workdir)
    captions = FakeCaptionClient(
        snippets=[Snippet(text="refreshed captions", start=0.0, duration=1.0)]
    )

    result = make_service(captions=captions).run(WATCH_URL, None, True)

    stored = json.loads((workdir / "output" / VIDEO_ID / "transcript.json").read_text())
    assert result.ok is True
    assert stored["snippets"][0]["text"] == "refreshed captions"
    assert captions.fetched == [(VIDEO_ID, "en", False)]


@pytest.mark.parametrize("req", ["REL-06"])
def test_refresh_removes_notes_and_warns(req, make_service, workdir):
    from conftest import seed_ingest

    out = seed_ingest(workdir)
    (out / "study_pack.json").write_text("{}")
    (out / "notes.md").write_text("old notes")
    (out / "study.pdf").write_bytes(b"%PDF old")

    result = make_service().run(WATCH_URL, None, True)

    assert result.ok is True
    assert not (out / "study_pack.json").exists()
    assert not (out / "notes.md").exists()
    assert not (out / "study.pdf").exists()
    assert result.warnings == [
        f"Warning: removed study notes for {VIDEO_ID}; "
        f"run youtube-notes notes {WATCH_URL} to regenerate"
    ]


@pytest.mark.parametrize(
    "missing",
    ["transcript.json", "metadata.json"],
)
@pytest.mark.parametrize("req", ["REL-07"])
def test_partial_or_invalid_cache_fails_without_youtube(
    req, missing, make_service, workdir
):
    from conftest import seed_ingest
    from fakes import FakeCaptionClient, FakeMetadataClient

    out = seed_ingest(workdir)
    (out / missing).unlink()
    captions = FakeCaptionClient()
    metadata = FakeMetadataClient()

    result = make_service(captions=captions, metadata=metadata).run(
        WATCH_URL, None, False
    )

    assert result.ok is False
    assert result.error_message == (
        f"Stored files for video {VIDEO_ID} are invalid; "
        f"run youtube-notes ingest {WATCH_URL} --refresh"
    )
    assert captions.listed == []
    assert captions.fetched == []
    assert metadata.fetched == []


@pytest.mark.parametrize("req", ["REL-32"])
def test_generated_captions_warn_on_ingest_and_cache_hit(
    req, make_service, workdir
):
    from fakes import FakeCaptionClient
    from youtube_notes.ingest.models import CaptionTrack

    tracks = [CaptionTrack(language="English", language_code="en", is_generated=True)]
    first = make_service(captions=FakeCaptionClient(tracks=tracks)).run(
        WATCH_URL, None, False
    )
    hit = make_service(captions=FakeCaptionClient(tracks=tracks)).run(
        WATCH_URL, None, False
    )

    warning = f"Warning: captions for {VIDEO_ID} are auto-generated"
    assert first.ok
    assert warning in first.warnings
    assert hit.ok
    assert warning in hit.warnings


@pytest.mark.parametrize("req", ["REL-34"])
def test_ingest_timeout_exhaustion_fails_and_keeps_previous_files(
    req, make_service, workdir
):
    from conftest import seed_ingest
    from fakes import FakeCaptionClient
    from youtube_notes.ingest.captions import CaptionTimeout

    out = seed_ingest(workdir)
    before = (out / "transcript.json").read_bytes()
    result = make_service(captions=FakeCaptionClient(error=CaptionTimeout())).run(
        WATCH_URL, None, True
    )

    assert not result.ok
    assert result.error_message == "Ingest failed"
    assert (out / "transcript.json").read_bytes() == before


@pytest.mark.parametrize("req", ["REL-41"])
def test_failed_ingest_refresh_leaves_previous_directory(
    req, make_service, workdir
):
    from conftest import seed_ingest
    from fakes import FakeCaptionClient
    from youtube_notes.ingest.captions import NoTranscript

    out = seed_ingest(workdir)
    (out / "notes.md").write_text("old notes")
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    result = make_service(captions=FakeCaptionClient(error=NoTranscript())).run(
        WATCH_URL, None, True
    )

    assert not result.ok
    assert {p.name: p.read_bytes() for p in out.iterdir()} == before
