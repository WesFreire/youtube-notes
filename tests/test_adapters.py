import io
import json
from contextlib import contextmanager
from urllib.error import HTTPError

import pytest
import youtube_transcript_api as yta

from youtube_notes.ingest import captions
from youtube_notes.ingest.metadata import YoutubeOEmbedClient


def _opener(body: bytes | None = None, error: Exception | None = None):
    calls = []

    @contextmanager
    def open_(url, timeout):
        calls.append((url, timeout))
        if error:
            raise error
        yield io.BytesIO(body)

    open_.calls = calls
    return open_


class _RaisingApi:
    def __init__(self, error: Exception) -> None:
        self.error = error

    def list(self, video_id):
        raise self.error


VID = "dQw4w9WgXcQ"


@pytest.mark.parametrize(
    ("library_error", "domain_error"),
    [
        pytest.param(
            yta.NoTranscriptFound(VID, ["en"], None),
            captions.NoTranscript,
            id="ING-14-NoTranscriptFound",
        ),
        pytest.param(
            yta.RequestBlocked(VID), captions.RequestBlocked, id="ING-15-RequestBlocked"
        ),
        pytest.param(
            yta.IpBlocked(VID), captions.RequestBlocked, id="ING-15-IpBlocked"
        ),
        pytest.param(
            yta.VideoUnavailable(VID),
            captions.VideoUnavailable,
            id="ING-16-VideoUnavailable",
        ),
        pytest.param(
            yta.TranscriptsDisabled(VID),
            captions.TranscriptsDisabled,
            id="ING-17-TranscriptsDisabled",
        ),
        pytest.param(
            yta.AgeRestricted(VID), captions.AgeRestricted, id="ING-18-AgeRestricted"
        ),
    ],
)
@pytest.mark.parametrize("method", ["list_tracks", "fetch_track"])
def test_caption_client_maps_library_errors(method, library_error, domain_error):
    client = captions.YoutubeCaptionClient(api=_RaisingApi(library_error))
    args = (VID,) if method == "list_tracks" else (VID, "en", False)

    with pytest.raises(domain_error):
        getattr(client, method)(*args)


@pytest.mark.parametrize("req", ["ING-09"])
def test_oembed_maps_title_and_author_name(req):
    opener = _opener(json.dumps({"title": "Graphs", "author_name": "CS"}).encode())

    meta = YoutubeOEmbedClient(opener).fetch("dQw4w9WgXcQ")

    assert meta.title == "Graphs"
    assert meta.channel == "CS"
    url, timeout = opener.calls[0]
    assert url.startswith("https://www.youtube.com/oembed?")
    assert "watch%3Fv%3DdQw4w9WgXcQ" in url
    assert timeout == 10


@pytest.mark.parametrize(
    "opener",
    [
        _opener(error=HTTPError("u", 400, "Bad Request", {}, None)),
        _opener(error=TimeoutError()),
        _opener(json.dumps({"title": "only title"}).encode()),
        _opener(b"not json"),
    ],
    ids=["http-400", "timeout", "missing-author", "bad-json"],
)
@pytest.mark.parametrize("req", ["ING-25"])
def test_oembed_failure_returns_none(req, opener):
    assert YoutubeOEmbedClient(opener).fetch("dQw4w9WgXcQ") is None
