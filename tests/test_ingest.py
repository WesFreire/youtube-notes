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


@pytest.mark.parametrize("req", ["ING-04"])
def test_fetched_video_id_mismatch_writes_nothing(req, make_service, workdir):
    from fakes import FakeCaptionClient

    service = make_service(captions=FakeCaptionClient(fetched_video_id="xxxxxxxxxxx"))

    result = service.run(WATCH_URL, None, False)

    assert result.ok is False
    assert not (workdir / "output").exists()
