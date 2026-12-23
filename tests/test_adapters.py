import io
import json
from contextlib import contextmanager
from urllib.error import HTTPError

import pytest
import requests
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


class _FakeCompletions:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response


class _FakeOpenAI:
    def __init__(self, completions):
        self.chat = type("Chat", (), {"completions": completions})()


def _settings(base_url=None):
    from youtube_notes.notes.settings import LlmSettings

    return LlmSettings(model="llama3", api_key="secret", base_url=base_url)


def _response(content, finish_reason):
    from types import SimpleNamespace

    message = SimpleNamespace(content=content)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=message, finish_reason=finish_reason)]
    )


@pytest.mark.parametrize("req", ["NOTE-14"])
def test_llm_client_sends_chat_request_with_model_and_returns_reply(req):
    from youtube_notes.notes.llm import LlmReply, OpenAICompatibleClient

    completions = _FakeCompletions(_response('{"a": 1}', "stop"))
    client = OpenAICompatibleClient(_settings(), client=_FakeOpenAI(completions))
    messages = [{"role": "user", "content": "hi"}]

    reply = client.complete(messages)

    assert reply == LlmReply(content='{"a": 1}', finish_reason="stop")
    assert completions.calls[0]["model"] == "llama3"
    assert completions.calls[0]["messages"] == messages


@pytest.mark.parametrize("req", ["NOTE-14"])
def test_llm_client_uses_base_url_and_key_when_set(req):
    from youtube_notes.notes.llm import OpenAICompatibleClient

    client = OpenAICompatibleClient(_settings("http://localhost:11434/v1/"))

    assert str(client.client.base_url) == "http://localhost:11434/v1/"
    assert client.client.api_key == "secret"


@pytest.mark.parametrize("req", ["NOTE-14"])
def test_llm_client_uses_openai_default_without_base_url(req, monkeypatch):
    from youtube_notes.notes.llm import OpenAICompatibleClient

    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    client = OpenAICompatibleClient(_settings())

    assert str(client.client.base_url) == "https://api.openai.com/v1/"


def _request():
    import httpx2

    return httpx2.Request("POST", "http://localhost/v1/chat/completions")


def _status_error(cls, status, message):
    import httpx2

    response = httpx2.Response(status, request=_request())
    return cls(message, response=response, body=None)


def _sdk_errors():
    import openai

    return {
        "auth": (
            _status_error(openai.AuthenticationError, 401, "bad key"),
            "The model provider rejected the API key",
        ),
        "unreachable": (
            openai.APIConnectionError(request=_request()),
            "Could not reach the model provider",
        ),
        "timeout": (
            openai.APITimeoutError(request=_request()),
            "The model provider timed out",
        ),
        "rate": (
            _status_error(openai.RateLimitError, 429, "slow down"),
            "The model provider rate-limited the request",
        ),
        "other": (
            _status_error(openai.BadRequestError, 400, "model 'x' not found"),
            "The model provider returned an error: model 'x' not found",
        ),
    }


@pytest.mark.parametrize("kind", ["auth", "unreachable", "timeout", "rate", "other"])
@pytest.mark.parametrize("req", ["NOTE-23"])
def test_llm_client_maps_sdk_errors_to_messages(req, kind):
    from youtube_notes.notes.llm import LlmError, OpenAICompatibleClient

    error, message = _sdk_errors()[kind]
    completions = _FakeCompletions(error=error)
    client = OpenAICompatibleClient(_settings(), client=_FakeOpenAI(completions))

    with pytest.raises(LlmError) as raised:
        client.complete([{"role": "user", "content": "hi"}])

    assert raised.value.message == message


def _client_answering(status, **response):
    import httpx2
    import openai

    from youtube_notes.notes.llm import OpenAICompatibleClient

    def handler(request):
        return httpx2.Response(status, **response)

    sdk = openai.OpenAI(
        api_key="secret",
        base_url="http://localhost/v1/",
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    )
    return OpenAICompatibleClient(_settings(), client=sdk)


@pytest.mark.parametrize(
    "status,response,detail",
    [
        (
            400,
            {"json": {"error": {"message": "model 'x' not found", "type": "invalid"}}},
            "model 'x' not found",
        ),
        (
            400,
            {"json": [{"error": {"code": 400, "message": "Model is not supported",
                                 "status": "INVALID_ARGUMENT"}}]},
            "Model is not supported",
        ),
        (500, {"text": "upstream exploded"}, "upstream exploded"),
    ],
)
@pytest.mark.parametrize("req", ["NOTE-23"])
def test_llm_client_reports_the_providers_own_error_message(
    req, status, response, detail
):
    from youtube_notes.notes.llm import LlmFailed

    client = _client_answering(status, **response)

    with pytest.raises(LlmFailed) as raised:
        client.complete([{"role": "user", "content": "hi"}])

    assert raised.value.message == f"The model provider returned an error: {detail}"


class _Snippet:
    text = "hi"
    start = 0.0
    duration = 1.0


class _Fetched:
    video_id = VID
    language = "English"
    language_code = "en"
    is_generated = False
    snippets = [_Snippet()]


class _Track:
    language = "English"
    language_code = "en"
    is_generated = False

    def fetch(self):
        return _Fetched()


class _FlakyApi:
    def __init__(self, error, fail_times):
        self.error = error
        self.fail_times = fail_times
        self.calls = 0

    def list(self, video_id):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise self.error
        return [_Track()]


@pytest.mark.parametrize(
    "error",
    [requests.Timeout(), requests.ConnectionError()],
)
@pytest.mark.parametrize("req", ["REL-33"])
def test_caption_list_retries_timeout_and_connection_errors(req, error):
    api = _FlakyApi(error, fail_times=2)
    client = captions.YoutubeCaptionClient(api=api)

    tracks = client.list_tracks(VID)

    assert tracks[0].language_code == "en"
    assert api.calls == 3


@pytest.mark.parametrize("req", ["REL-34"])
def test_caption_list_stops_after_three_timeouts(req):
    api = _FlakyApi(requests.Timeout(), fail_times=3)
    client = captions.YoutubeCaptionClient(api=api)

    with pytest.raises(captions.CaptionTimeout):
        client.list_tracks(VID)

    assert api.calls == 3


@pytest.mark.parametrize("req", ["REL-35"])
def test_caption_list_does_not_retry_blocked_request(req):
    api = _RaisingApi(yta.RequestBlocked(VID))
    api.calls = 0
    original = api.list

    def counted(video_id):
        api.calls += 1
        return original(video_id)

    api.list = counted
    client = captions.YoutubeCaptionClient(api=api)

    with pytest.raises(captions.RequestBlocked):
        client.list_tracks(VID)

    assert api.calls == 1


@pytest.mark.parametrize("req", ["REL-44"])
def test_llm_client_keeps_sdk_default_retries(req, monkeypatch):
    import openai

    from youtube_notes.notes.llm import OpenAICompatibleClient

    captured = {}

    class FakeOpenAI:
        def __init__(self, **kwargs):
            captured.update(kwargs)
            self.chat = type("Chat", (), {"completions": _FakeCompletions(_response("{}", "stop"))})()

    monkeypatch.setattr(openai, "OpenAI", FakeOpenAI)
    OpenAICompatibleClient(_settings())

    assert "max_retries" not in captured
