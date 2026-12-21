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


@pytest.mark.parametrize("req", ["ING-04"])
def test_fetched_video_id_mismatch_writes_nothing(req, make_service, workdir):
    from fakes import FakeCaptionClient

    service = make_service(captions=FakeCaptionClient(fetched_video_id="xxxxxxxxxxx"))

    result = service.run(WATCH_URL, None, False)

    assert result.ok is False
    assert not (workdir / "output").exists()
