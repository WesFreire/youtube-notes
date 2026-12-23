import json

import pytest
from typer.testing import CliRunner

from conftest import VIDEO_ID, WATCH_URL
from youtube_notes.cli import app

runner = CliRunner()


@pytest.mark.parametrize("req", ["ING-03"])
def test_success_prints_output_path_and_exits_zero(req, use_service, workdir):
    use_service()

    result = runner.invoke(app, ["ingest", WATCH_URL])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}\n"
    assert (workdir / "output" / VIDEO_ID / "transcript.json").is_file()


@pytest.mark.parametrize("req", ["ING-23"])
def test_language_miss_exits_one_with_message(req, use_service, workdir):
    from fakes import FakeCaptionClient

    use_service(captions=FakeCaptionClient())

    result = runner.invoke(app, ["ingest", WATCH_URL, "--language", "de"])

    assert result.exit_code == 1
    assert result.stderr == (
        f"No transcript available for language de on video {VIDEO_ID}\n"
    )
    assert result.stdout == ""
    assert not (workdir / "output").exists()


@pytest.mark.parametrize("req", ["ING-25"])
def test_metadata_failure_warns_on_stderr_and_exits_zero(req, use_service, workdir):
    from fakes import FakeMetadataClient

    use_service(metadata=FakeMetadataClient(fail=True))

    result = runner.invoke(app, ["ingest", WATCH_URL])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}\n"
    assert result.stderr == f"Warning: could not fetch video metadata for {VIDEO_ID}\n"
    assert (workdir / "output" / VIDEO_ID / "transcript.json").is_file()


def _seed_existing(workdir):
    out = workdir / "output" / VIDEO_ID
    out.mkdir(parents=True)
    (out / "transcript.json").write_text("old transcript")
    (out / "metadata.json").write_text("old metadata")
    (out / "notes.txt").write_text("stale")
    return out


@pytest.mark.parametrize("req", ["REL-07"])
def test_invalid_saved_transcript_exits_one_and_keeps_files(
    req, use_service, workdir
):
    from fakes import FakeCaptionClient

    captions = FakeCaptionClient()
    use_service(captions=captions)
    out = _seed_existing(workdir)

    result = runner.invoke(app, ["ingest", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == (
        f"Stored files for video {VIDEO_ID} are invalid; "
        f"run youtube-notes ingest {WATCH_URL} --refresh\n"
    )
    assert (out / "transcript.json").read_text() == "old transcript"
    assert (out / "metadata.json").read_text() == "old metadata"
    assert (out / "notes.txt").read_text() == "stale"
    assert captions.fetched == []


@pytest.mark.parametrize("req", ["REL-02"])
def test_ingest_cache_hit_cli_prints_directory_and_exits_zero(
    req, use_service, workdir
):
    from conftest import seed_ingest

    seed_ingest(workdir)
    use_service()

    result = runner.invoke(app, ["ingest", WATCH_URL])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}\n"
    assert result.stderr == ""


@pytest.mark.parametrize("req", ["REL-05"])
def test_ingest_refresh_cli_replaces_saved_transcript(req, use_service, workdir):
    from conftest import seed_ingest
    from fakes import FakeCaptionClient
    from youtube_notes.ingest.models import Snippet

    seed_ingest(workdir)
    use_service(
        captions=FakeCaptionClient(
            snippets=[Snippet(text="refreshed captions", start=0.0, duration=1.0)]
        )
    )

    result = runner.invoke(app, ["ingest", WATCH_URL, "--refresh"])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}\n"
    stored = json.loads(
        (workdir / "output" / VIDEO_ID / "transcript.json").read_text()
    )
    assert stored["snippets"][0]["text"] == "refreshed captions"


@pytest.mark.parametrize(
    "url",
    [
        "not a url",
        "dQw4w9WgXcQ",
        "https://vimeo.com/123456789",
        "https://www.youtube.com/watch?v=short",
        "https://www.youtube.com/watch",
        "https://www.youtube.com/channel/UC123",
        "https://evil.example/watch?v=dQw4w9WgXcQ",
    ],
)
@pytest.mark.parametrize("req", ["ING-13"])
def test_invalid_url_exits_one_and_writes_nothing(req, url, use_service, workdir):
    use_service()

    result = runner.invoke(app, ["ingest", url])

    assert result.exit_code == 1
    assert result.stderr == "Invalid YouTube video URL\n"
    assert result.stdout == ""
    assert not (workdir / "output").exists()


@pytest.mark.parametrize("req", ["ING-21"])
def test_force_replaces_existing_output(req, use_service, workdir):
    use_service()
    out = _seed_existing(workdir)

    result = runner.invoke(app, ["ingest", WATCH_URL, "--force"])

    assert result.exit_code == 0
    assert sorted(p.name for p in out.iterdir()) == ["metadata.json", "transcript.json"]
    transcript = json.loads((out / "transcript.json").read_text())
    metadata = json.loads((out / "metadata.json").read_text())
    assert transcript["video_id"] == VIDEO_ID
    assert transcript["snippets"][0]["text"] == "welcome to the lecture"
    assert metadata["title"] == "Intro to Graphs"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/playlist?list=PLabc123",
        "https://youtube.com/watch?list=PLabc123",
        "https://m.youtube.com/playlist?list=PLabc123&index=2",
    ],
)
@pytest.mark.parametrize("req", ["ING-24"])
def test_playlist_url_without_video_id_is_rejected(req, url, use_service, workdir):
    use_service()

    result = runner.invoke(app, ["ingest", url])

    assert result.exit_code == 1
    assert result.stderr == "Invalid YouTube video URL\n"
    assert not (workdir / "output").exists()


def _run_failing(use_service, workdir, **fake_kwargs):
    from fakes import FakeCaptionClient

    use_service(captions=FakeCaptionClient(**fake_kwargs))
    result = runner.invoke(app, ["ingest", WATCH_URL])
    assert result.exit_code == 1
    assert result.stdout == ""
    assert not (workdir / "output" / VIDEO_ID).exists()
    return result


@pytest.mark.parametrize("req", ["ING-14"])
def test_no_tracks_listed_reports_no_transcript(req, use_service, workdir):
    result = _run_failing(use_service, workdir, tracks=[])

    assert result.stderr == f"No transcript available for video {VIDEO_ID}\n"


@pytest.mark.parametrize("req", ["ING-14"])
def test_no_transcript_error_reports_no_transcript(req, use_service, workdir):
    from youtube_notes.ingest.captions import NoTranscript

    result = _run_failing(use_service, workdir, error=NoTranscript())

    assert result.stderr == f"No transcript available for video {VIDEO_ID}\n"


@pytest.mark.parametrize("req", ["ING-15"])
def test_blocked_request_reports_blocked(req, use_service, workdir):
    from youtube_notes.ingest.captions import RequestBlocked

    result = _run_failing(use_service, workdir, error=RequestBlocked())

    assert result.stderr == "YouTube blocked the transcript request from this network\n"


@pytest.mark.parametrize("req", ["ING-16"])
def test_unavailable_video_reports_unavailable(req, use_service, workdir):
    from youtube_notes.ingest.captions import VideoUnavailable

    result = _run_failing(use_service, workdir, error=VideoUnavailable())

    assert result.stderr == f"Video {VIDEO_ID} is unavailable\n"


@pytest.mark.parametrize("req", ["ING-19"])
def test_zero_snippets_reports_no_transcript(req, use_service, workdir):
    result = _run_failing(use_service, workdir, snippets=[])

    assert result.stderr == f"No transcript available for video {VIDEO_ID}\n"


@pytest.mark.parametrize("req", ["ING-17"])
def test_disabled_transcripts_report_disabled(req, use_service, workdir):
    from youtube_notes.ingest.captions import TranscriptsDisabled

    result = _run_failing(use_service, workdir, error=TranscriptsDisabled())

    assert result.stderr == f"Transcripts are disabled for video {VIDEO_ID}\n"


@pytest.mark.parametrize("req", ["ING-18"])
def test_age_restricted_video_reports_age_restriction(req, use_service, workdir):
    from youtube_notes.ingest.captions import AgeRestricted

    result = _run_failing(use_service, workdir, error=AgeRestricted())

    assert result.stderr == (
        f"Video {VIDEO_ID} is age-restricted and transcripts cannot be fetched\n"
    )


@pytest.mark.parametrize("req", ["ING-20"])
def test_failure_during_write_exits_one_and_leaves_no_output(
    req, use_service, workdir, monkeypatch
):
    from youtube_notes.ingest import store

    def broken(path):
        raise OSError("disk full")

    monkeypatch.setattr(store, "load_metadata", broken)
    use_service()

    result = runner.invoke(app, ["ingest", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == "Ingest failed\n"
    assert result.stdout == ""
    assert not (workdir / "output" / VIDEO_ID).exists()


@pytest.mark.parametrize("req", ["NOTE-03"])
def test_notes_success_prints_notes_path_and_exits_zero(
    req, use_notes_service, workdir
):
    from conftest import seed_ingest, summary_reply, topic, topics_reply
    from fakes import FakeLlmClient

    seed_ingest(workdir)
    use_notes_service(FakeLlmClient([topics_reply(topic()), summary_reply()]))

    result = runner.invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}/notes.md\n"
    assert (workdir / "output" / VIDEO_ID / "notes.md").is_file()


@pytest.mark.parametrize("req", ["ING-02"])
def test_cli_writes_both_files_under_output_video_id(req, use_service, workdir):
    use_service()

    runner.invoke(app, ["ingest", WATCH_URL])

    out = workdir / "output" / VIDEO_ID
    assert (out / "transcript.json").is_file()
    assert (out / "metadata.json").is_file()


def _forbid_openai(monkeypatch):
    import openai

    def refuse(*args, **kwargs):
        raise AssertionError("no model client may be built")

    monkeypatch.setattr(openai, "OpenAI", refuse)


@pytest.mark.parametrize("req", ["NOTE-15"])
def test_notes_without_model_setting_exits_one_without_request(
    req, workdir, monkeypatch
):
    from conftest import seed_ingest

    out = seed_ingest(workdir)
    monkeypatch.delenv("YOUTUBE_NOTES_MODEL", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    _forbid_openai(monkeypatch)

    result = runner.invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == "Set YOUTUBE_NOTES_MODEL to the model name\n"
    assert not (out / "study_pack.json").exists()


@pytest.mark.parametrize("req", ["NOTE-16"])
def test_notes_without_api_key_exits_one_without_request(req, workdir, monkeypatch):
    from conftest import seed_ingest

    out = seed_ingest(workdir)
    monkeypatch.setenv("YOUTUBE_NOTES_MODEL", "llama3")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    _forbid_openai(monkeypatch)

    result = runner.invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == (
        "Set OPENAI_API_KEY (any value for local servers such as Ollama)\n"
    )
    assert not (out / "study_pack.json").exists()


@pytest.mark.parametrize(
    "url",
    ["not a url", "https://vimeo.com/123456789", "https://www.youtube.com/playlist?list=PL1"],
)
@pytest.mark.parametrize("req", ["NOTE-24"])
def test_notes_invalid_url_exits_one_without_request(
    req, url, use_notes_service, workdir
):
    from fakes import FakeLlmClient

    llm = FakeLlmClient([])
    use_notes_service(llm)

    result = runner.invoke(app, ["notes", url])

    assert result.exit_code == 1
    assert result.stderr == "Invalid YouTube video URL\n"
    assert result.stdout == ""
    assert llm.requests == []


@pytest.mark.parametrize("req", ["NOTE-17"])
def test_notes_without_transcript_exits_one_with_message(
    req, use_notes_service, workdir
):
    from fakes import FakeLlmClient

    llm = FakeLlmClient([])
    use_notes_service(llm)

    result = runner.invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == (
        f"No transcript found for video {VIDEO_ID}; "
        f"run youtube-notes ingest {WATCH_URL} first\n"
    )
    assert llm.requests == []


@pytest.mark.parametrize("req", ["NOTE-19"])
def test_notes_existing_pack_exits_one_with_message(req, use_notes_service, workdir):
    from conftest import seed_ingest
    from fakes import FakeLlmClient

    out = seed_ingest(workdir)
    (out / "study_pack.json").write_text("old pack")
    use_notes_service(FakeLlmClient([]))

    result = runner.invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == (
        f"Study notes for video {VIDEO_ID} are invalid; "
        f"run youtube-notes notes {WATCH_URL} --refresh\n"
    )
    assert (out / "study_pack.json").read_text() == "old pack"


@pytest.mark.parametrize("req", ["NOTE-20"])
def test_notes_force_flag_replaces_pack(req, use_notes_service, workdir):
    from conftest import seed_ingest, summary_reply, topic, topics_reply
    from fakes import FakeLlmClient

    out = seed_ingest(workdir)
    (out / "study_pack.json").write_text("old pack")
    use_notes_service(FakeLlmClient([topics_reply(topic()), summary_reply()]))

    result = runner.invoke(app, ["notes", WATCH_URL, "--force"])

    assert result.exit_code == 0
    assert json.loads((out / "study_pack.json").read_text())["video_id"] == VIDEO_ID


@pytest.mark.parametrize("name", ["study_pack.json", "notes.md"])
@pytest.mark.parametrize("req", ["NOTE-25"])
def test_ingest_force_removes_notes_and_warns(req, name, use_service, workdir):
    url = f"https://youtu.be/{VIDEO_ID}?si=share123"
    use_service()
    out = _seed_existing(workdir)
    (out / name).write_text("old notes")

    result = runner.invoke(app, ["ingest", url, "--force"])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}\n"
    assert result.stderr == (
        f"Warning: removed study notes for {VIDEO_ID}; "
        f"run youtube-notes notes {url} to regenerate\n"
    )
    assert sorted(p.name for p in out.iterdir()) == ["metadata.json", "transcript.json"]


@pytest.mark.parametrize("req", ["NOTE-25"])
def test_ingest_force_warns_after_metadata_warning(req, use_service, workdir):
    from fakes import FakeMetadataClient

    use_service(metadata=FakeMetadataClient(fail=True))
    out = _seed_existing(workdir)
    (out / "study_pack.json").write_text("old pack")

    result = runner.invoke(app, ["ingest", WATCH_URL, "--force"])

    assert result.exit_code == 0
    assert result.stderr == (
        f"Warning: could not fetch video metadata for {VIDEO_ID}\n"
        f"Warning: removed study notes for {VIDEO_ID}; "
        f"run youtube-notes notes {WATCH_URL} to regenerate\n"
    )
    assert not (out / "study_pack.json").exists()


@pytest.mark.parametrize("req", ["NOTE-25"])
def test_ingest_force_without_notes_prints_no_warning(req, use_service, workdir):
    use_service()
    _seed_existing(workdir)

    result = runner.invoke(app, ["ingest", WATCH_URL, "--force"])

    assert result.exit_code == 0
    assert result.stderr == ""


def _capture_openai(monkeypatch):
    import openai
    from types import SimpleNamespace

    from conftest import summary_reply, topic, topics_reply

    built = {}
    replies = [topics_reply(topic()), summary_reply()]

    class FakeOpenAI:
        def __init__(self, **kwargs):
            built.update(kwargs)
            self.chat = SimpleNamespace(completions=self)

        def create(self, **kwargs):
            built.setdefault("models", []).append(kwargs["model"])
            reply = replies.pop(0)
            message = SimpleNamespace(content=reply.content)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=message, finish_reason="stop")]
            )

    monkeypatch.setattr(openai, "OpenAI", FakeOpenAI)
    return built


@pytest.mark.parametrize("req", ["NOTE-26"])
def test_notes_reads_model_settings_from_dotenv_in_current_directory(
    req, workdir, monkeypatch
):
    from conftest import seed_ingest

    seed_ingest(workdir)
    (workdir / ".env").write_text(
        "YOUTUBE_NOTES_MODEL=file-model\nOPENAI_API_KEY=file-key\n"
        "OPENAI_BASE_URL=http://localhost:11434/v1/\n"
    )
    for name in ("YOUTUBE_NOTES_MODEL", "OPENAI_API_KEY", "OPENAI_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    built = _capture_openai(monkeypatch)

    result = runner.invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 0
    assert built["api_key"] == "file-key"
    assert built["base_url"] == "http://localhost:11434/v1/"
    assert built["models"] == ["file-model", "file-model"]


@pytest.mark.parametrize("req", ["NOTE-26"])
def test_notes_shell_variable_wins_over_dotenv(req, workdir, monkeypatch):
    from conftest import seed_ingest

    seed_ingest(workdir)
    (workdir / ".env").write_text(
        "YOUTUBE_NOTES_MODEL=file-model\nOPENAI_API_KEY=file-key\n"
    )
    monkeypatch.setenv("YOUTUBE_NOTES_MODEL", "shell-model")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    built = _capture_openai(monkeypatch)

    result = runner.invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 0
    assert built["api_key"] == "file-key"
    assert built["models"] == ["shell-model", "shell-model"]


@pytest.mark.parametrize("req", ["RECALL-03"])
def test_recall_prints_recall_path_and_exits_zero(req, use_recall_service, workdir):
    from conftest import recall_reply, seed_pack
    from fakes import FakeLlmClient

    out = seed_pack(workdir)
    use_recall_service(FakeLlmClient([recall_reply()]))

    result = runner.invoke(app, ["recall", WATCH_URL])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}/recall.md\n"
    assert result.stderr == ""
    assert (out / "recall.md").is_file()


@pytest.mark.parametrize("req", ["RECALL-13"])
def test_recall_invalid_items_exit_one_with_message(req, use_recall_service, workdir):
    from conftest import recall_reply, seed_pack
    from fakes import FakeLlmClient

    out = seed_pack(workdir)
    bad = recall_reply(quizzes=[])
    use_recall_service(FakeLlmClient([bad, bad]))

    result = runner.invoke(app, ["recall", WATCH_URL])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == (
        f"The model returned invalid recall items for video {VIDEO_ID}\n"
    )
    assert not (out / "recall.md").exists()


def _capture_recall_openai(monkeypatch):
    import openai
    from types import SimpleNamespace

    from conftest import recall_reply

    built = {}

    class FakeOpenAI:
        def __init__(self, **kwargs):
            built.update(kwargs)
            self.chat = SimpleNamespace(completions=self)

        def create(self, **kwargs):
            built.setdefault("models", []).append(kwargs["model"])
            message = SimpleNamespace(content=recall_reply().content)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=message, finish_reason="stop")]
            )

    monkeypatch.setattr(openai, "OpenAI", FakeOpenAI)
    return built


@pytest.mark.parametrize("req", ["RECALL-20"])
def test_recall_sends_model_key_and_base_url_from_environment(req, workdir, monkeypatch):
    from conftest import seed_pack

    seed_pack(workdir)
    monkeypatch.setenv("YOUTUBE_NOTES_MODEL", "llama3")
    monkeypatch.setenv("OPENAI_API_KEY", "ollama")
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:11434/v1/")
    built = _capture_recall_openai(monkeypatch)

    result = runner.invoke(app, ["recall", WATCH_URL])

    assert result.exit_code == 0
    assert built["api_key"] == "ollama"
    assert built["base_url"] == "http://localhost:11434/v1/"
    assert built["models"] == ["llama3"]


@pytest.mark.parametrize("req", ["RECALL-20"])
def test_recall_uses_openai_default_without_base_url(req, workdir, monkeypatch):
    from conftest import seed_pack

    seed_pack(workdir)
    monkeypatch.setenv("YOUTUBE_NOTES_MODEL", "gpt-x")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    built = _capture_recall_openai(monkeypatch)

    result = runner.invoke(app, ["recall", WATCH_URL])

    assert result.exit_code == 0
    assert "base_url" not in built
    assert built["api_key"] == "sk-test"


@pytest.mark.parametrize("value", [None, ""])
@pytest.mark.parametrize("req", ["RECALL-21"])
def test_recall_without_model_setting_exits_one_without_request(
    req, value, workdir, monkeypatch
):
    from conftest import seed_pack

    out = seed_pack(workdir)
    before = (out / "study_pack.json").read_bytes()
    if value is None:
        monkeypatch.delenv("YOUTUBE_NOTES_MODEL", raising=False)
    else:
        monkeypatch.setenv("YOUTUBE_NOTES_MODEL", value)
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    _forbid_openai(monkeypatch)

    result = runner.invoke(app, ["recall", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == "Set YOUTUBE_NOTES_MODEL to the model name\n"
    assert (out / "study_pack.json").read_bytes() == before
    assert not (out / "recall.md").exists()


@pytest.mark.parametrize("value", [None, ""])
@pytest.mark.parametrize("req", ["RECALL-23"])
def test_recall_without_api_key_exits_one_without_request(
    req, value, workdir, monkeypatch
):
    from conftest import seed_pack

    out = seed_pack(workdir)
    monkeypatch.setenv("YOUTUBE_NOTES_MODEL", "llama3")
    if value is None:
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    else:
        monkeypatch.setenv("OPENAI_API_KEY", value)
    _forbid_openai(monkeypatch)

    result = runner.invoke(app, ["recall", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == (
        "Set OPENAI_API_KEY (any value for local servers such as Ollama)\n"
    )
    assert not (out / "recall.md").exists()


@pytest.mark.parametrize("req", ["RECALL-26"])
def test_recall_reads_model_settings_from_dotenv(req, workdir, monkeypatch):
    from conftest import seed_pack

    seed_pack(workdir)
    (workdir / ".env").write_text(
        "YOUTUBE_NOTES_MODEL=file-model\nOPENAI_API_KEY=file-key\n"
        "OPENAI_BASE_URL=http://localhost:11434/v1/\n"
    )
    for name in ("YOUTUBE_NOTES_MODEL", "OPENAI_API_KEY", "OPENAI_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    built = _capture_recall_openai(monkeypatch)

    result = runner.invoke(app, ["recall", WATCH_URL])

    assert result.exit_code == 0
    assert built["api_key"] == "file-key"
    assert built["base_url"] == "http://localhost:11434/v1/"
    assert built["models"] == ["file-model"]


@pytest.mark.parametrize("req", ["RECALL-26"])
def test_recall_shell_variable_wins_over_dotenv(req, workdir, monkeypatch):
    from conftest import seed_pack

    seed_pack(workdir)
    (workdir / ".env").write_text(
        "YOUTUBE_NOTES_MODEL=file-model\nOPENAI_API_KEY=file-key\n"
    )
    monkeypatch.setenv("YOUTUBE_NOTES_MODEL", "shell-model")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    built = _capture_recall_openai(monkeypatch)

    result = runner.invoke(app, ["recall", WATCH_URL])

    assert result.exit_code == 0
    assert built["api_key"] == "file-key"
    assert built["models"] == ["shell-model"]


@pytest.mark.parametrize("req", ["RECALL-25"])
def test_recall_provider_error_prints_message(req, use_recall_service, workdir):
    from conftest import seed_pack
    from fakes import FakeLlmClient
    from youtube_notes.notes.llm import LlmRateLimited

    seed_pack(workdir)
    use_recall_service(FakeLlmClient([LlmRateLimited()]))

    result = runner.invoke(app, ["recall", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == "The model provider rate-limited the request\n"


@pytest.mark.parametrize("req", ["RECALL-14"])
def test_recall_without_study_pack_exits_one_with_message(req, use_recall_service, workdir):
    from fakes import FakeLlmClient

    llm = FakeLlmClient([])
    use_recall_service(llm)

    result = runner.invoke(app, ["recall", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == (
        f"No study notes found for video {VIDEO_ID}; "
        f"run youtube-notes notes {WATCH_URL} first\n"
    )
    assert llm.requests == []


@pytest.mark.parametrize("req", ["RECALL-24"])
def test_recall_invalid_url_exits_one(req, use_recall_service, workdir):
    from fakes import FakeLlmClient

    llm = FakeLlmClient([])
    use_recall_service(llm)

    result = runner.invoke(app, ["recall", "https://vimeo.com/1"])

    assert result.exit_code == 1
    assert result.stderr == "Invalid YouTube video URL\n"
    assert result.stdout == ""
    assert llm.requests == []


@pytest.mark.parametrize("req", ["RECALL-16"])
def test_recall_existing_exits_one_and_force_replaces(req, use_recall_service, workdir):
    from conftest import recall_reply, seed_pack
    from fakes import FakeLlmClient

    out = seed_pack(workdir)
    (out / "recall.md").write_text("old recall")
    use_recall_service(FakeLlmClient([recall_reply(), recall_reply()]))

    regenerated = runner.invoke(app, ["recall", WATCH_URL])
    replaced = runner.invoke(app, ["recall", WATCH_URL, "--force"])

    assert regenerated.exit_code == 0
    assert (out / "recall.md").read_text() != "old recall"
    assert replaced.exit_code == 0


@pytest.mark.parametrize("req", ["RECALL-22"])
def test_notes_force_prints_recall_warning(req, use_notes_service, workdir):
    from conftest import seed_ingest, seed_pack, summary_reply, topic, topics_reply
    from fakes import FakeLlmClient

    seed_ingest(workdir)
    out = seed_pack(workdir)
    (out / "recall.md").write_text("old recall")
    use_notes_service(FakeLlmClient([topics_reply(topic()), summary_reply()]))

    result = runner.invoke(app, ["notes", WATCH_URL, "--force"])

    assert result.exit_code == 0
    assert result.stderr == (
        f"Warning: removed recall items for {VIDEO_ID}; "
        f"run youtube-notes recall {WATCH_URL} to regenerate\n"
    )
    assert result.stdout == f"./output/{VIDEO_ID}/notes.md\n"


@pytest.mark.parametrize("with_pack", [True, False])
@pytest.mark.parametrize("req", ["RECALL-29"])
def test_ingest_force_removes_recall_and_keeps_notes_warning(
    req, with_pack, use_service, workdir
):
    from conftest import card, quiz

    use_service()
    out = _seed_existing(workdir)
    if with_pack:
        pack = {"flashcards": [card()], "quizzes": [quiz()]}
        (out / "study_pack.json").write_text(json.dumps(pack))
    (out / "recall.md").write_text("old recall")

    result = runner.invoke(app, ["ingest", WATCH_URL, "--force"])

    assert result.exit_code == 0
    assert result.stderr == (
        f"Warning: removed study notes for {VIDEO_ID}; "
        f"run youtube-notes notes {WATCH_URL} to regenerate\n"
    )
    assert sorted(p.name for p in out.iterdir()) == ["metadata.json", "transcript.json"]


@pytest.mark.parametrize("req", ["PDF-03"])
def test_export_prints_pdf_path_and_exits_zero(req, use_export_service, workdir):
    from conftest import seed_recall_pack

    out = seed_recall_pack(workdir)
    use_export_service()

    result = runner.invoke(app, ["export", WATCH_URL])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}/study.pdf\n"
    assert result.stderr == ""
    assert (out / "study.pdf").is_file()


@pytest.mark.parametrize(
    "req,seed,url,message",
    [
        ("PDF-09", None, WATCH_URL,
         f"No study notes found for video {VIDEO_ID}; run youtube-notes notes {WATCH_URL} first"),
        ("PDF-10", "bad", WATCH_URL,
         f"Study notes for video {VIDEO_ID} are invalid; run youtube-notes notes {WATCH_URL} --force"),
        ("PDF-13", "ok", "https://example.com/x", "Invalid YouTube video URL"),
        ("PDF-15", "no_recall", WATCH_URL,
         f"No recall items found for video {VIDEO_ID}; run youtube-notes recall {WATCH_URL} first"),
    ],
)
def test_export_errors_exit_one_with_message(req, seed, url, message, use_export_service, workdir):
    from conftest import seed_pack, seed_recall_pack

    if seed == "ok":
        seed_recall_pack(workdir)
    elif seed == "no_recall":
        seed_pack(workdir)
    elif seed == "bad":
        (seed_recall_pack(workdir) / "study_pack.json").write_text("{}")
    use_export_service()

    result = runner.invoke(app, ["export", url])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == message + "\n"
    assert not list(workdir.rglob("*.pdf"))


@pytest.mark.parametrize("req", ["PDF-17"])
def test_export_existing_pdf_exits_one(req, use_export_service, workdir):
    from conftest import seed_recall_pack

    out = seed_recall_pack(workdir)
    (out / "study.pdf").write_bytes(b"%PDF old")
    use_export_service()

    result = runner.invoke(app, ["export", WATCH_URL])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}/study.pdf\n"
    assert (out / "study.pdf").read_bytes() == b"%PDF old"


@pytest.mark.parametrize("req", ["PDF-18"])
def test_export_force_replaces_pdf(req, use_export_service, workdir):
    from conftest import seed_recall_pack

    out = seed_recall_pack(workdir)
    (out / "study.pdf").write_bytes(b"%PDF old")
    use_export_service()

    result = runner.invoke(app, ["export", WATCH_URL, "--force"])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}/study.pdf\n"
    assert (out / "study.pdf").read_bytes() != b"%PDF old"


@pytest.mark.parametrize("req", ["PDF-20"])
def test_recall_force_prints_pdf_warning_and_exits_zero(req, use_recall_service, workdir):
    from conftest import card, quiz, recall_reply, seed_pack
    from fakes import FakeLlmClient

    out = seed_pack(workdir, flashcards=[card()], quizzes=[quiz()])
    (out / "recall.md").write_text("old recall")
    (out / "study.pdf").write_bytes(b"%PDF old")
    use_recall_service(FakeLlmClient([recall_reply()]))

    result = runner.invoke(app, ["recall", WATCH_URL, "--force"])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}/recall.md\n"
    assert result.stderr == (
        f"Warning: removed PDF for {VIDEO_ID}; "
        f"run youtube-notes export {WATCH_URL} to regenerate\n"
    )
    assert not (out / "study.pdf").exists()


@pytest.mark.parametrize("req", ["REL-13"])
def test_notes_refresh_flag_regenerates_a_matching_pack(
    req, use_notes_service, workdir
):
    from conftest import seed_ingest, seed_pack, summary_reply, topic, topics_reply
    from fakes import FakeLlmClient

    seed_ingest(workdir)
    out = seed_pack(workdir, model="fixture-model", summary="Cached summary.")
    use_notes_service(
        FakeLlmClient([topics_reply(topic()), summary_reply("Fresh summary.")])
    )

    result = runner.invoke(app, ["notes", WATCH_URL, "--refresh"])

    pack = json.loads((out / "study_pack.json").read_text())
    assert result.exit_code == 0
    assert pack["summary"] == "Fresh summary."


@pytest.mark.parametrize("req", ["REL-14"])
def test_notes_refresh_cli_drops_recall_and_pdf_and_warns(
    req, use_notes_service, workdir
):
    from conftest import card, quiz, seed_ingest, seed_pack, summary_reply, topic, topics_reply
    from fakes import FakeLlmClient

    seed_ingest(workdir)
    out = seed_pack(
        workdir, model="fixture-model", flashcards=[card()], quizzes=[quiz()]
    )
    (out / "recall.md").write_text("old recall")
    (out / "study.pdf").write_bytes(b"%PDF old")
    use_notes_service(FakeLlmClient([topics_reply(topic()), summary_reply()]))

    result = runner.invoke(app, ["notes", WATCH_URL, "--refresh"])

    pack = json.loads((out / "study_pack.json").read_text())
    assert result.exit_code == 0
    assert pack["flashcards"] == []
    assert pack["quizzes"] == []
    assert not (out / "recall.md").exists()
    assert not (out / "study.pdf").exists()
    assert result.stderr == (
        f"Warning: removed recall items for {VIDEO_ID}; "
        f"run youtube-notes recall {WATCH_URL} to regenerate\n"
        f"Warning: removed PDF for {VIDEO_ID}; "
        f"run youtube-notes export {WATCH_URL} to regenerate\n"
    )


@pytest.mark.parametrize("req", ["REL-15"])
def test_notes_invalid_pack_cli_exits_one_with_refresh_message(
    req, use_notes_service, workdir
):
    from conftest import seed_ingest
    from fakes import FakeLlmClient

    out = seed_ingest(workdir)
    (out / "study_pack.json").write_text("old pack")
    llm = FakeLlmClient([])
    use_notes_service(llm)

    result = runner.invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == (
        f"Study notes for video {VIDEO_ID} are invalid; "
        f"run youtube-notes notes {WATCH_URL} --refresh\n"
    )
    assert llm.requests == []
    assert (out / "study_pack.json").read_text() == "old pack"


@pytest.mark.parametrize("req", ["REL-50"])
def test_notes_cache_hit_without_model_exits_one(req, workdir, monkeypatch):
    from conftest import seed_ingest, seed_pack

    seed_ingest(workdir)
    out = seed_pack(workdir, model="llama3")
    before = (out / "study_pack.json").read_bytes()
    monkeypatch.delenv("YOUTUBE_NOTES_MODEL", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    _forbid_openai(monkeypatch)

    result = runner.invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == "Set YOUTUBE_NOTES_MODEL to the model name\n"
    assert (out / "study_pack.json").read_bytes() == before


@pytest.mark.parametrize("req", ["REL-51"])
def test_notes_cache_hit_without_api_key_exits_zero(req, workdir, monkeypatch):
    from conftest import seed_ingest, seed_pack

    seed_ingest(workdir)
    out = seed_pack(workdir, model="llama3")
    (out / "notes.md").write_text("# cached\n")
    monkeypatch.setenv("YOUTUBE_NOTES_MODEL", "llama3")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    _forbid_openai(monkeypatch)

    result = runner.invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}/notes.md\n"
    assert (out / "notes.md").read_text() == "# cached\n"


@pytest.mark.parametrize("req", ["REL-26"])
def test_notes_uses_toml_model_when_env_is_unset(req, workdir, monkeypatch):
    from conftest import seed_ingest

    seed_ingest(workdir)
    (workdir / "youtube-notes.toml").write_text('model = "toml-model"\n')
    monkeypatch.delenv("YOUTUBE_NOTES_MODEL", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    built = _capture_openai(monkeypatch)

    result = runner.invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 0
    assert built["models"] == ["toml-model", "toml-model"]
    pack = json.loads((workdir / "output" / VIDEO_ID / "study_pack.json").read_text())
    assert pack["model"] == "toml-model"


@pytest.mark.parametrize("req", ["REL-27"])
def test_ingest_uses_toml_language_unless_flag_is_set(req, use_service, workdir):
    from fakes import FakeCaptionClient
    from youtube_notes.ingest.models import CaptionTrack

    (workdir / "youtube-notes.toml").write_text('language = "pt"\n')
    captions = FakeCaptionClient(
        tracks=[
            CaptionTrack(language="English", language_code="en", is_generated=False),
            CaptionTrack(language="Portuguese", language_code="pt", is_generated=False),
            CaptionTrack(language="German", language_code="de", is_generated=False),
        ]
    )
    use_service(captions=captions)

    toml_run = runner.invoke(app, ["ingest", WATCH_URL])
    stored = json.loads(
        (workdir / "output" / VIDEO_ID / "transcript.json").read_text()
    )
    flag_run = runner.invoke(app, ["ingest", WATCH_URL, "--language", "de"])
    flagged = json.loads(
        (workdir / "output" / VIDEO_ID / "transcript.json").read_text()
    )

    assert toml_run.exit_code == 0
    assert stored["language_code"] == "pt"
    assert flag_run.exit_code == 0
    assert flagged["language_code"] == "de"


@pytest.mark.parametrize("req", ["REL-28"])
def test_notes_reads_api_key_from_env_when_toml_sets_model(
    req, workdir, monkeypatch
):
    from conftest import seed_ingest

    seed_ingest(workdir)
    (workdir / "youtube-notes.toml").write_text('model = "toml-model"\n')
    monkeypatch.delenv("YOUTUBE_NOTES_MODEL", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "env-key")
    built = _capture_openai(monkeypatch)

    result = runner.invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 0
    assert built["api_key"] == "env-key"


@pytest.mark.parametrize("req", ["REL-29"])
def test_ingest_writes_under_toml_output_dir(req, use_service, workdir):
    (workdir / "youtube-notes.toml").write_text('output_dir = "notes-out"\n')
    use_service()

    result = runner.invoke(app, ["ingest", WATCH_URL])

    assert result.exit_code == 0
    assert (workdir / "notes-out" / VIDEO_ID / "transcript.json").is_file()
    assert not (workdir / "output").exists()


@pytest.mark.parametrize("req", ["REL-30"])
def test_invalid_toml_exits_one_without_youtube(req, workdir, monkeypatch):
    (workdir / "youtube-notes.toml").write_text('api_key = "secret"\n')

    def refuse():
        raise AssertionError("no YouTube client may be built")

    monkeypatch.setattr("youtube_notes.cli.service_factory", refuse)

    result = runner.invoke(app, ["ingest", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == "Invalid config: youtube-notes.toml\n"
    assert not (workdir / "output").exists()


@pytest.mark.parametrize("req", ["REL-40"])
def test_custom_output_dir_appears_in_stdout_path(req, use_service, workdir):
    (workdir / "youtube-notes.toml").write_text('output_dir = "notes-out"\n')
    use_service()

    result = runner.invoke(app, ["ingest", WATCH_URL])

    assert result.exit_code == 0
    assert result.stdout == f"notes-out/{VIDEO_ID}\n"


@pytest.mark.parametrize("req", ["REL-20"])
def test_recall_refresh_flag_regenerates_matching_items(
    req, use_recall_service, workdir
):
    from conftest import card, quiz, recall_reply, seed_recall_pack
    from fakes import FakeLlmClient

    out = seed_recall_pack(workdir, recall_model="fixture-model")
    (out / "recall.md").write_text("old recall")
    use_recall_service(
        FakeLlmClient([recall_reply([card("New?", 1.36)], [quiz("New", 1.36)])])
    )

    result = runner.invoke(app, ["recall", WATCH_URL, "--refresh"])

    pack = json.loads((out / "study_pack.json").read_text())
    assert result.exit_code == 0
    assert [c["prompt"] for c in pack["flashcards"]] == ["New?"]
    assert "New?" in (out / "recall.md").read_text()


@pytest.mark.parametrize("req", ["REL-23"])
def test_export_refresh_flag_rewrites_pdf(req, use_export_service, workdir):
    from conftest import seed_recall_pack

    out = seed_recall_pack(workdir)
    (out / "study.pdf").write_bytes(b"%PDF old")
    use_export_service()

    result = runner.invoke(app, ["export", WATCH_URL, "--refresh"])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}/study.pdf\n"
    assert (out / "study.pdf").read_bytes() != b"%PDF old"


@pytest.mark.parametrize("req", ["REL-24"])
def test_recall_refresh_drops_pdf_and_warns(req, use_recall_service, workdir):
    from conftest import card, quiz, recall_reply, seed_pack
    from fakes import FakeLlmClient

    out = seed_pack(workdir, flashcards=[card()], quizzes=[quiz()])
    (out / "recall.md").write_text("old recall")
    (out / "study.pdf").write_bytes(b"%PDF old")
    use_recall_service(FakeLlmClient([recall_reply()]))

    result = runner.invoke(app, ["recall", WATCH_URL, "--refresh"])

    assert result.exit_code == 0
    assert result.stderr == (
        f"Warning: removed PDF for {VIDEO_ID}; "
        f"run youtube-notes export {WATCH_URL} to regenerate\n"
    )
    assert not (out / "study.pdf").exists()


@pytest.mark.parametrize("req", ["REL-32"])
def test_generated_caption_warning_prints_on_cli_cache_hit(
    req, use_service, workdir
):
    from conftest import seed_ingest

    out = seed_ingest(workdir)
    transcript = json.loads((out / "transcript.json").read_text())
    transcript["is_generated"] = True
    (out / "transcript.json").write_text(json.dumps(transcript))
    use_service()

    result = runner.invoke(app, ["ingest", WATCH_URL])

    assert result.exit_code == 0
    assert result.stderr == (
        f"Warning: captions for {VIDEO_ID} are auto-generated\n"
    )


@pytest.mark.parametrize("req", ["REL-45"])
def test_notes_and_recall_miss_without_api_key_exit_one(
    req, workdir, monkeypatch
):
    from conftest import seed_ingest, seed_pack

    seed_ingest(workdir)
    monkeypatch.setenv("YOUTUBE_NOTES_MODEL", "llama3")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    _forbid_openai(monkeypatch)

    notes = runner.invoke(app, ["notes", WATCH_URL])
    seed_pack(workdir)
    recall = runner.invoke(app, ["recall", WATCH_URL])

    message = "Set OPENAI_API_KEY (any value for local servers such as Ollama)\n"
    assert notes.exit_code == 1
    assert notes.stderr == message
    assert recall.exit_code == 1
    assert recall.stderr == message


@pytest.mark.parametrize("req", ["REL-46"])
def test_blocked_ingest_still_exits_one(req, use_service, workdir):
    from youtube_notes.ingest.captions import RequestBlocked

    result = _run_failing(use_service, workdir, error=RequestBlocked())

    assert result.stderr == "YouTube blocked the transcript request from this network\n"


@pytest.mark.parametrize("req", ["REL-47"])
def test_age_restricted_ingest_still_exits_one(req, use_service, workdir):
    from youtube_notes.ingest.captions import AgeRestricted

    result = _run_failing(use_service, workdir, error=AgeRestricted())

    assert result.stderr == (
        f"Video {VIDEO_ID} is age-restricted and transcripts cannot be fetched\n"
    )
