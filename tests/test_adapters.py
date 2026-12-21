import io
import json
from contextlib import contextmanager
from urllib.error import HTTPError

import pytest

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
