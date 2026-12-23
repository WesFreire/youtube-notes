import json

import pytest

from conftest import (
    VIDEO_ID,
    WATCH_URL,
    seed_ingest,
    summary_reply,
    topic,
    topics_reply,
)
from fakes import FakeLlmClient
from youtube_notes.notes.llm import LlmReply
from youtube_notes.notes.models import StudyPack


def _full_topic():
    return topic(
        "Graphs",
        1.36,
        explanation="Graphs are nodes and edges.",
        subtopics=[{"title": "Edges", "explanation": "Edges link nodes."}],
        definitions=[{"term": "Node", "definition": "A vertex."}],
        key_concepts=["adjacency"],
        examples=["road maps"],
    )


@pytest.mark.parametrize("req", ["NOTE-01"])
def test_reads_saved_transcript_and_metadata(req, make_notes_service, workdir):
    seed_ingest(workdir)
    llm = FakeLlmClient([topics_reply(topic()), summary_reply()])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    topics_request = llm.requests[0][-1]["content"]
    assert "[1.36] welcome to the lecture" in topics_request
    assert "[3.04] today we cover graphs" in topics_request
    pack = json.loads((workdir / "output" / VIDEO_ID / "study_pack.json").read_text())
    assert pack["title"] == "Intro to Graphs"


@pytest.mark.parametrize("req", ["NOTE-02"])
def test_success_writes_study_pack_and_notes(req, make_notes_service, workdir):
    out = seed_ingest(workdir)
    llm = FakeLlmClient([topics_reply(topic()), summary_reply()])

    make_notes_service(llm).run(WATCH_URL, force=False)

    assert (out / "study_pack.json").is_file()
    assert (out / "notes.md").is_file()


@pytest.mark.parametrize("req", ["NOTE-03"])
def test_success_returns_notes_path(req, make_notes_service, workdir):
    seed_ingest(workdir)
    llm = FakeLlmClient([topics_reply(topic()), summary_reply()])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    assert result.output_path == f"./output/{VIDEO_ID}/notes.md"


@pytest.mark.parametrize("bad_start", [2.0, 1.3, 9999.0])
@pytest.mark.parametrize("req", ["NOTE-05"])
def test_topic_start_not_matching_a_snippet_is_rejected(
    req, bad_start, make_notes_service, workdir
):
    out = seed_ingest(workdir)
    llm = FakeLlmClient(
        [topics_reply(topic(start=bad_start))] * 2 + [summary_reply()]
    )

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert not (out / "study_pack.json").exists()
    assert not (out / "notes.md").exists()


@pytest.mark.parametrize("req", ["NOTE-05"])
def test_topic_start_equal_to_a_snippet_start_is_accepted(
    req, make_notes_service, workdir
):
    out = seed_ingest(workdir)
    llm = FakeLlmClient([topics_reply(topic(start=3.04)), summary_reply()])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    pack = json.loads((out / "study_pack.json").read_text())
    assert [t["start"] for t in pack["topics"]] == [3.04]


@pytest.mark.parametrize("req", ["NOTE-06"])
def test_requests_instruct_the_transcript_language(req, make_notes_service, workdir):
    seed_ingest(workdir, language_code="pt-BR")
    llm = FakeLlmClient([topics_reply(topic()), summary_reply()])

    make_notes_service(llm).run(WATCH_URL, force=False)

    assert len(llm.requests) == 2
    for request in llm.requests:
        system = request[0]["content"]
        assert "Write every field in the language with code `pt-BR`" in system


@pytest.mark.parametrize("req", ["NOTE-07"])
def test_topics_are_stored_in_ascending_start_order(req, make_notes_service, workdir):
    out = seed_ingest(workdir)
    llm = FakeLlmClient(
        [topics_reply(topic("Later", 3.04), topic("Earlier", 1.36)), summary_reply()]
    )

    make_notes_service(llm).run(WATCH_URL, force=False)

    pack = json.loads((out / "study_pack.json").read_text())
    assert [t["title"] for t in pack["topics"]] == ["Earlier", "Later"]
    assert [t["start"] for t in pack["topics"]] == [1.36, 3.04]


@pytest.mark.parametrize("req", ["NOTE-08"])
def test_notes_markdown_layout(req, make_notes_service, workdir):
    from youtube_notes.ingest.models import Snippet

    snippets = [
        Snippet(text="intro", start=1.36, duration=1.0),
        Snippet(text="trees", start=75.9, duration=1.0),
        Snippet(text="late", start=3725.4, duration=1.0),
    ]
    out = seed_ingest(workdir, snippets=snippets)
    llm = FakeLlmClient(
        [
            topics_reply(
                _full_topic(),
                topic("Trees", 75.9, explanation="Trees have no cycles."),
                topic("Wrap\nup", 3725.4, explanation="Line one.\nLine two."),
            ),
            summary_reply("Graphs intro.", ["Use graphs.", "Multi\nline  takeaway"]),
        ]
    )

    make_notes_service(llm).run(WATCH_URL, force=False)

    assert (out / "notes.md").read_text() == (
        "# Intro to Graphs\n\n"
        f"[{WATCH_URL}]({WATCH_URL})\n\n"
        "## Summary\n\nGraphs intro.\n\n"
        "## Key Takeaways\n\n- Use graphs.\n- Multi line takeaway\n\n"
        f"## Graphs [0:01](https://youtu.be/{VIDEO_ID}?t=1)\n\n"
        "Graphs are nodes and edges.\n\n"
        "### Edges\n\nEdges link nodes.\n\n"
        "**Definitions**\n\n- **Node**: A vertex.\n\n"
        "**Key concepts**\n\n- adjacency\n\n"
        "**Examples**\n\n- road maps\n\n"
        f"## Trees [1:15](https://youtu.be/{VIDEO_ID}?t=75)\n\n"
        "Trees have no cycles.\n\n"
        f"## Wrap up [1:02:05](https://youtu.be/{VIDEO_ID}?t=3725)\n\n"
        "Line one.\nLine two.\n"
    )


def _long_snippets():
    from youtube_notes.ingest.models import Snippet

    return [
        Snippet(text=f"part {i} " + "x" * 40, start=float(i * 10), duration=9.0)
        for i in range(6)
    ]


@pytest.mark.parametrize("req", ["NOTE-09"])
def test_chunks_cover_every_snippet_exactly_once_in_order(req):
    from youtube_notes.notes.chunks import chunk_snippets

    snippets = _long_snippets()

    chunks = chunk_snippets(snippets, limit=100)

    assert len(chunks) == 3
    assert [s for chunk in chunks for s in chunk] == snippets


@pytest.mark.parametrize("req", ["NOTE-09"])
def test_short_transcript_is_one_chunk(req):
    from youtube_notes.notes.chunks import chunk_snippets

    snippets = _long_snippets()

    assert chunk_snippets(snippets, limit=10_000) == [snippets]


@pytest.mark.parametrize("req", ["NOTE-09"])
def test_long_transcript_gets_topics_per_chunk_merged_in_order(
    req, make_notes_service, workdir
):
    out = seed_ingest(workdir, snippets=_long_snippets())
    llm = FakeLlmClient(
        [
            topics_reply(topic("A", 0.0)),
            topics_reply(topic("B", 30.0), topic("B0", 20.0)),
            topics_reply(topic("C", 40.0)),
            summary_reply(),
        ]
    )

    result = make_notes_service(llm, chunk_limit=100).run(WATCH_URL, force=False)

    assert result.ok
    sent = [r[-1]["content"] for r in llm.requests[:3]]
    assert "[0.0] part 0" in sent[0] and "[10.0] part 1" in sent[0]
    assert "[20.0] part 2" in sent[1] and "[30.0] part 3" in sent[1]
    assert "[40.0] part 4" in sent[2] and "[50.0] part 5" in sent[2]
    assert "part 2" not in sent[0] and "part 4" not in sent[1]
    pack = json.loads((out / "study_pack.json").read_text())
    assert [t["title"] for t in pack["topics"]] == ["A", "B0", "B", "C"]


@pytest.mark.parametrize("req", ["NOTE-10"])
def test_failed_chunk_fails_the_run_and_writes_nothing(
    req, make_notes_service, workdir
):
    out = seed_ingest(workdir, snippets=_long_snippets())
    bad = LlmReply(content="not json", finish_reason="stop")
    llm = FakeLlmClient(
        [topics_reply(topic("A", 0.0)), bad, bad, topics_reply(topic("C", 40.0)),
         summary_reply()]
    )

    result = make_notes_service(llm, chunk_limit=100).run(WATCH_URL, force=False)

    assert not result.ok
    assert not (out / "study_pack.json").exists()
    assert not (out / "notes.md").exists()


@pytest.mark.parametrize("req", ["NOTE-11"])
def test_chunk_whose_topics_point_outside_it_is_rejected(
    req, make_notes_service, workdir
):
    out = seed_ingest(workdir, snippets=_long_snippets())
    outside = topics_reply(topic("B", 0.0))
    llm = FakeLlmClient(
        [topics_reply(topic("A", 0.0)), outside, outside,
         topics_reply(topic("C", 40.0)), summary_reply()]
    )

    result = make_notes_service(llm, chunk_limit=100).run(WATCH_URL, force=False)

    assert not result.ok
    assert not (out / "study_pack.json").exists()


@pytest.mark.parametrize("req", ["NOTE-11"])
def test_every_chunk_contributes_a_topic_within_it(req, make_notes_service, workdir):
    out = seed_ingest(workdir, snippets=_long_snippets())
    llm = FakeLlmClient(
        [topics_reply(topic("A", 10.0)), topics_reply(topic("B", 20.0)),
         topics_reply(topic("C", 50.0)), summary_reply()]
    )

    make_notes_service(llm, chunk_limit=100).run(WATCH_URL, force=False)

    pack = json.loads((out / "study_pack.json").read_text())
    starts = [t["start"] for t in pack["topics"]]
    for chunk_starts in ([0.0, 10.0], [20.0, 30.0], [40.0, 50.0]):
        assert any(s in chunk_starts for s in starts)


@pytest.mark.parametrize("req", ["NOTE-09"])
def test_summary_is_requested_in_stages_when_topics_exceed_the_limit(
    req, make_notes_service, workdir
):
    out = seed_ingest(workdir, snippets=_long_snippets())
    long = "y" * 80
    llm = FakeLlmClient(
        [
            topics_reply(*[topic(f"T{i}", s, explanation=long) for i, s in
                           enumerate([0.0, 10.0])]),
            topics_reply(*[topic(f"U{i}", s, explanation=long) for i, s in
                           enumerate([30.0, 40.0])]),
            summary_reply("first half", ["a"]),
            summary_reply("second half", ["b"]),
            summary_reply("whole lecture", ["a", "b"]),
        ]
    )

    result = make_notes_service(llm, chunk_limit=150, summary_limit=250).run(
        WATCH_URL, force=False
    )

    assert result.ok
    summary_requests = [r[-1]["content"] for r in llm.requests[2:]]
    assert len(summary_requests) == 3
    assert all(len(r) < 400 for r in summary_requests[:2])
    assert "first half" in summary_requests[2] and "second half" in summary_requests[2]
    pack = json.loads((out / "study_pack.json").read_text())
    assert pack["summary"] == "whole lecture"
    assert pack["takeaways"] == ["a", "b"]


_INVALID_REPLIES = {
    "not json": LlmReply(content="Here are your notes!", finish_reason="stop"),
    "schema": LlmReply(content=json.dumps({"topics": []}), finish_reason="stop"),
    "bad start": topics_reply(topic(start=2.0)),
    "length": LlmReply(
        content=topics_reply(topic()).content, finish_reason="length"
    ),
}


@pytest.mark.parametrize("kind", list(_INVALID_REPLIES))
@pytest.mark.parametrize("req", ["NOTE-12"])
def test_invalid_reply_gets_one_retry_with_the_error(
    req, kind, make_notes_service, workdir
):
    out = seed_ingest(workdir)
    bad = _INVALID_REPLIES[kind]
    llm = FakeLlmClient([bad, topics_reply(topic()), summary_reply()])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    assert len(llm.requests) == 3
    retry = llm.requests[1]
    assert retry[: len(llm.requests[0])] == llm.requests[0]
    assert retry[-2] == {"role": "assistant", "content": bad.content}
    assert retry[-1]["role"] == "user"
    assert retry[-1]["content"].startswith("Your reply was invalid: ")
    assert len(retry[-1]["content"]) > len("Your reply was invalid: . ")
    assert (out / "study_pack.json").is_file()


@pytest.mark.parametrize("req", ["NOTE-12"])
def test_retry_error_names_the_problem(req, make_notes_service, workdir):
    seed_ingest(workdir)
    llm = FakeLlmClient(
        [_INVALID_REPLIES["bad start"], topics_reply(topic()), summary_reply()]
    )

    make_notes_service(llm).run(WATCH_URL, force=False)

    assert "2.0" in llm.requests[1][-1]["content"]


@pytest.mark.parametrize("req", ["NOTE-12"])
def test_invalid_summary_reply_is_retried(req, make_notes_service, workdir):
    out = seed_ingest(workdir)
    bad = LlmReply(content=json.dumps({"summary": "x", "takeaways": []}),
                   finish_reason="stop")
    llm = FakeLlmClient([topics_reply(topic()), bad, summary_reply("Fixed.")])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    assert len(llm.requests) == 3
    assert json.loads((out / "study_pack.json").read_text())["summary"] == "Fixed."


@pytest.mark.parametrize("kind", list(_INVALID_REPLIES))
@pytest.mark.parametrize("req", ["NOTE-13"])
def test_second_invalid_reply_fails_with_message_and_writes_nothing(
    req, kind, make_notes_service, workdir
):
    out = seed_ingest(workdir)
    bad = _INVALID_REPLIES[kind]
    llm = FakeLlmClient([bad, bad, summary_reply()])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        f"The model returned invalid study notes for video {VIDEO_ID}"
    )
    assert len(llm.requests) == 2
    assert not (out / "study_pack.json").exists()
    assert not (out / "notes.md").exists()


@pytest.mark.parametrize("req", ["NOTE-13"])
def test_cli_prints_invalid_notes_message_and_exits_one(
    req, use_notes_service, workdir
):
    from typer.testing import CliRunner

    from youtube_notes.cli import app

    out = seed_ingest(workdir)
    bad = _INVALID_REPLIES["not json"]
    use_notes_service(FakeLlmClient([bad, bad]))

    result = CliRunner().invoke(app, ["notes", WATCH_URL])

    assert result.exit_code == 1
    assert result.stderr == (
        f"The model returned invalid study notes for video {VIDEO_ID}\n"
    )
    assert result.stdout == ""
    assert not (out / "study_pack.json").exists()


@pytest.mark.parametrize("req", ["NOTE-04"])
def test_study_pack_holds_every_field(req, make_notes_service, workdir):
    out = seed_ingest(workdir, language_code="en")
    llm = FakeLlmClient(
        [topics_reply(_full_topic()), summary_reply("Graphs intro.", ["Use graphs."])]
    )

    make_notes_service(llm).run(WATCH_URL, force=False)

    pack = json.loads((out / "study_pack.json").read_text())
    StudyPack.model_validate(pack)
    assert pack["video_id"] == VIDEO_ID
    assert pack["title"] == "Intro to Graphs"
    assert pack["source_url"] == WATCH_URL
    assert pack["language_code"] == "en"
    assert pack["summary"] == "Graphs intro."
    assert pack["takeaways"] == ["Use graphs."]
    assert pack["topics"] == [
        {
            "title": "Graphs",
            "start": 1.36,
            "explanation": "Graphs are nodes and edges.",
            "subtopics": [{"title": "Edges", "explanation": "Edges link nodes."}],
            "definitions": [{"term": "Node", "definition": "A vertex."}],
            "key_concepts": ["adjacency"],
            "examples": ["road maps"],
        }
    ]


@pytest.mark.parametrize(
    "environ,message",
    [
        ({"OPENAI_API_KEY": "k"}, "Set YOUTUBE_NOTES_MODEL to the model name"),
        ({"OPENAI_API_KEY": "k", "YOUTUBE_NOTES_MODEL": "  "},
         "Set YOUTUBE_NOTES_MODEL to the model name"),
    ],
)
@pytest.mark.parametrize("req", ["NOTE-15"])
def test_missing_model_setting_raises_its_message(req, environ, message):
    from youtube_notes.notes.settings import MissingSetting, load_settings

    with pytest.raises(MissingSetting, match="^" + message + "$"):
        load_settings(environ)


@pytest.mark.parametrize("key", [None, ""])
@pytest.mark.parametrize("req", ["NOTE-16"])
def test_missing_api_key_raises_its_message(req, key):
    from youtube_notes.notes.settings import MissingSetting, load_settings

    environ = {"YOUTUBE_NOTES_MODEL": "llama3"}
    if key is not None:
        environ["OPENAI_API_KEY"] = key

    with pytest.raises(MissingSetting) as raised:
        load_settings(environ)

    assert str(raised.value) == (
        "Set OPENAI_API_KEY (any value for local servers such as Ollama)"
    )


@pytest.mark.parametrize("req", ["NOTE-14"])
def test_settings_read_model_key_and_base_url(req):
    from youtube_notes.notes.settings import load_settings

    settings = load_settings(
        {"YOUTUBE_NOTES_MODEL": "llama3", "OPENAI_API_KEY": "ollama",
         "OPENAI_BASE_URL": "http://localhost:11434/v1/"}
    )

    assert (settings.model, settings.api_key, settings.base_url) == (
        "llama3", "ollama", "http://localhost:11434/v1/"
    )
    assert load_settings(
        {"YOUTUBE_NOTES_MODEL": "m", "OPENAI_API_KEY": "k", "OPENAI_BASE_URL": ""}
    ).base_url is None


def _provider_errors():
    from youtube_notes.notes.llm import (
        LlmAuthRejected,
        LlmFailed,
        LlmRateLimited,
        LlmTimeout,
        LlmUnreachable,
    )

    return [
        (LlmAuthRejected(), "The model provider rejected the API key"),
        (LlmUnreachable(), "Could not reach the model provider"),
        (LlmTimeout(), "The model provider timed out"),
        (LlmRateLimited(), "The model provider rate-limited the request"),
        (LlmFailed("model not found"),
         "The model provider returned an error: model not found"),
    ]


@pytest.mark.parametrize("index", range(5))
@pytest.mark.parametrize("req", ["NOTE-23"])
def test_provider_error_fails_with_its_message_and_writes_nothing(
    req, index, make_notes_service, workdir
):
    out = seed_ingest(workdir, snippets=_long_snippets())
    error, message = _provider_errors()[index]
    llm = FakeLlmClient([topics_reply(topic("A", 0.0)), error])

    result = make_notes_service(llm, chunk_limit=100).run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == message
    assert len(llm.requests) == 2
    assert not (out / "study_pack.json").exists()
    assert not (out / "notes.md").exists()


@pytest.mark.parametrize("req", ["NOTE-17"])
def test_missing_transcript_fails_without_request(req, make_notes_service, workdir):
    url = f"https://youtu.be/{VIDEO_ID}?si=share123"
    llm = FakeLlmClient([])

    result = make_notes_service(llm).run(url, force=False)

    assert not result.ok
    assert result.error_message == (
        f"No transcript found for video {VIDEO_ID}; "
        f"run youtube-notes ingest {url} first"
    )
    assert llm.requests == []


def _break_transcript(out):
    (out / "transcript.json").write_text("{not json")


def _transcript_fails_schema(out):
    (out / "transcript.json").write_text(json.dumps({"video_id": VIDEO_ID}))


def _zero_snippets(out):
    data = json.loads((out / "transcript.json").read_text())
    data["snippets"] = []
    (out / "transcript.json").write_text(json.dumps(data))


def _missing_metadata(out):
    (out / "metadata.json").unlink()


def _invalid_metadata(out):
    (out / "metadata.json").write_text(json.dumps({"title": "x"}))


@pytest.mark.parametrize(
    "corrupt",
    [_break_transcript, _transcript_fails_schema, _zero_snippets,
     _missing_metadata, _invalid_metadata],
)
@pytest.mark.parametrize("req", ["NOTE-18"])
def test_invalid_stored_files_fail_without_request(
    req, corrupt, make_notes_service, workdir
):
    out = seed_ingest(workdir)
    corrupt(out)
    llm = FakeLlmClient([])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        f"Stored files for video {VIDEO_ID} are invalid; "
        f"run youtube-notes ingest {WATCH_URL} --force"
    )
    assert llm.requests == []
    assert not (out / "study_pack.json").exists()


@pytest.mark.parametrize(
    "replies",
    [
        "success",
        "invalid",
        "provider",
    ],
)
@pytest.mark.parametrize("req", ["NOTE-22"])
def test_ingest_files_stay_byte_for_byte_unchanged(
    req, replies, make_notes_service, workdir
):
    from youtube_notes.notes.llm import LlmUnreachable

    out = seed_ingest(workdir)
    before = {n: (out / n).read_bytes() for n in ("transcript.json", "metadata.json")}
    bad = LlmReply(content="nope", finish_reason="stop")
    llm = FakeLlmClient(
        {
            "success": [topics_reply(topic()), summary_reply()],
            "invalid": [bad, bad],
            "provider": [LlmUnreachable()],
        }[replies]
    )

    make_notes_service(llm).run(WATCH_URL, force=False)

    after = {n: (out / n).read_bytes() for n in ("transcript.json", "metadata.json")}
    assert after == before


def _seed_old_pack(out):
    (out / "study_pack.json").write_text("old pack")
    (out / "notes.md").write_text("old notes")


@pytest.mark.parametrize("req", ["NOTE-19"])
def test_existing_pack_without_force_is_refused_without_request(
    req, make_notes_service, workdir
):
    out = seed_ingest(workdir)
    _seed_old_pack(out)
    llm = FakeLlmClient([])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        f"Study notes for video {VIDEO_ID} are invalid; "
        f"run youtube-notes notes {WATCH_URL} --refresh"
    )
    assert llm.requests == []
    assert (out / "study_pack.json").read_text() == "old pack"
    assert (out / "notes.md").read_text() == "old notes"


@pytest.mark.parametrize("req", ["NOTE-20"])
def test_force_replaces_existing_pack_and_notes(req, make_notes_service, workdir):
    out = seed_ingest(workdir)
    _seed_old_pack(out)
    llm = FakeLlmClient([topics_reply(topic("New topic")), summary_reply("New.")])

    result = make_notes_service(llm).run(WATCH_URL, force=True)

    assert result.ok
    pack = json.loads((out / "study_pack.json").read_text())
    assert pack["summary"] == "New."
    assert "## New topic" in (out / "notes.md").read_text()
    assert sorted(p.name for p in out.iterdir()) == [
        "metadata.json", "notes.md", "study_pack.json", "transcript.json"
    ]


def _fail_placing_notes_md(monkeypatch):
    from pathlib import Path

    real_rename = Path.rename

    def rename(self, target):
        if Path(target).name == "notes.md" and ".notes-tmp-" in str(self):
            raise OSError("disk full")
        return real_rename(self, target)

    monkeypatch.setattr(Path, "rename", rename)


@pytest.mark.parametrize("req", ["NOTE-21"])
def test_failure_while_publishing_keeps_previous_pair(
    req, make_notes_service, workdir, monkeypatch
):
    out = seed_ingest(workdir)
    _seed_old_pack(out)
    _fail_placing_notes_md(monkeypatch)
    llm = FakeLlmClient([topics_reply(topic()), summary_reply()])

    result = make_notes_service(llm).run(WATCH_URL, force=True)

    assert not result.ok
    assert (out / "study_pack.json").read_text() == "old pack"
    assert (out / "notes.md").read_text() == "old notes"
    assert sorted(p.name for p in out.iterdir()) == [
        "metadata.json", "notes.md", "study_pack.json", "transcript.json"
    ]


@pytest.mark.parametrize("req", ["NOTE-21"])
def test_failure_while_publishing_leaves_no_new_files(
    req, make_notes_service, workdir, monkeypatch
):
    out = seed_ingest(workdir)
    _fail_placing_notes_md(monkeypatch)
    llm = FakeLlmClient([topics_reply(topic()), summary_reply()])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert sorted(p.name for p in out.iterdir()) == ["metadata.json", "transcript.json"]


@pytest.mark.parametrize("req", ["NOTE-21"])
def test_transcript_replaced_mid_run_publishes_nothing(
    req, make_notes_service, workdir
):
    out = seed_ingest(workdir)

    class ReingestingLlm(FakeLlmClient):
        def complete(self, messages):
            (out / "transcript.json").write_text(
                (out / "transcript.json").read_text().replace("graphs", "trees")
            )
            return super().complete(messages)

    llm = ReingestingLlm([topics_reply(topic()), summary_reply()])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert not (out / "study_pack.json").exists()
    assert not (out / "notes.md").exists()


_DOTENV = (
    "YOUTUBE_NOTES_MODEL=from-file\n"
    "OPENAI_API_KEY=file-key\n"
    "OPENAI_BASE_URL=http://localhost:11434/v1/\n"
)


@pytest.mark.parametrize("req", ["NOTE-26"])
def test_dotenv_fills_variables_missing_from_the_environment(req, tmp_path):
    from youtube_notes.notes.settings import load_settings, with_dotenv

    (tmp_path / ".env").write_text(_DOTENV)

    settings = load_settings(with_dotenv({}, tmp_path / ".env"))

    assert (settings.model, settings.api_key, settings.base_url) == (
        "from-file", "file-key", "http://localhost:11434/v1/"
    )


@pytest.mark.parametrize("req", ["NOTE-26"])
def test_environment_wins_over_dotenv_when_set_and_non_empty(req, tmp_path):
    from youtube_notes.notes.settings import load_settings, with_dotenv

    (tmp_path / ".env").write_text(_DOTENV)
    shell = {"YOUTUBE_NOTES_MODEL": "from-shell", "OPENAI_API_KEY": "shell-key"}

    settings = load_settings(with_dotenv(shell, tmp_path / ".env"))

    assert (settings.model, settings.api_key) == ("from-shell", "shell-key")
    assert settings.base_url == "http://localhost:11434/v1/"


@pytest.mark.parametrize("empty", ["", "   "])
@pytest.mark.parametrize("req", ["NOTE-26"])
def test_dotenv_replaces_an_empty_environment_value(req, empty, tmp_path):
    from youtube_notes.notes.settings import load_settings, with_dotenv

    (tmp_path / ".env").write_text(_DOTENV)
    shell = {"OPENAI_API_KEY": empty, "YOUTUBE_NOTES_MODEL": empty}

    settings = load_settings(with_dotenv(shell, tmp_path / ".env"))

    assert (settings.model, settings.api_key) == ("from-file", "file-key")


@pytest.mark.parametrize("req", ["NOTE-26"])
def test_missing_dotenv_leaves_the_environment_unchanged(req, tmp_path):
    from youtube_notes.notes.settings import with_dotenv

    shell = {"OPENAI_API_KEY": "k", "PATH": "/bin"}

    assert with_dotenv(shell, tmp_path / ".env") == shell


@pytest.mark.parametrize("req", ["NOTE-26"])
def test_dotenv_ignores_variables_other_than_the_three_settings(req, tmp_path):
    from youtube_notes.notes.settings import with_dotenv

    (tmp_path / ".env").write_text("OTHER=1\nOPENAI_API_KEY=file-key\n")

    assert with_dotenv({}, tmp_path / ".env") == {"OPENAI_API_KEY": "file-key"}


@pytest.mark.parametrize("req", ["NOTE-08"])
def test_topic_heading_escapes_backslashes_and_brackets(req, make_notes_service, workdir):
    out = seed_ingest(workdir)
    llm = FakeLlmClient(
        [topics_reply(topic("Arrays [part 1] and a\\b", 1.36)), summary_reply()]
    )

    make_notes_service(llm).run(WATCH_URL, force=False)

    headings = [l for l in (out / "notes.md").read_text().splitlines()
                if l.startswith("## ") and "youtu.be" in l]
    assert headings == [
        f"## Arrays \\[part 1\\] and a\\\\b [0:01](https://youtu.be/{VIDEO_ID}?t=1)"
    ]


PDF_WARNING = (
    f"Warning: removed PDF for {VIDEO_ID}; run youtube-notes export {WATCH_URL} to regenerate"
)


def _seed_pdf(workdir):
    from conftest import seed_pack

    seed_ingest(workdir)
    out = seed_pack(workdir)
    (out / "study.pdf").write_bytes(b"%PDF old")
    return out


def _notes_force_run(make_notes_service):
    llm = FakeLlmClient([topics_reply(topic()), summary_reply()])
    return make_notes_service(llm).run(WATCH_URL, force=True)


@pytest.mark.parametrize("req", ["PDF-19"])
def test_notes_force_removes_pdf_and_warns(req, make_notes_service, workdir):
    out = _seed_pdf(workdir)

    result = _notes_force_run(make_notes_service)

    assert result.ok
    assert not (out / "study.pdf").exists()
    assert result.warnings == [PDF_WARNING]
    assert not [p for p in out.iterdir() if p.name.startswith(".notes-")]


@pytest.mark.parametrize("req", ["PDF-19"])
def test_notes_force_with_recall_and_pdf_warns_for_both(req, make_notes_service, workdir):
    out = _seed_pdf(workdir)
    (out / "recall.md").write_text("old recall")

    result = _notes_force_run(make_notes_service)

    assert result.ok
    assert result.warnings == [
        f"Warning: removed recall items for {VIDEO_ID}; "
        f"run youtube-notes recall {WATCH_URL} to regenerate",
        PDF_WARNING,
    ]


@pytest.mark.parametrize("req", ["PDF-19"])
def test_notes_force_failure_restores_pdf(req, make_notes_service, workdir, monkeypatch):
    from pathlib import Path

    out = _seed_pdf(workdir)
    real_rename = Path.rename

    def rename(self, target):
        if Path(target).name == "notes.md" and ".notes-tmp-" in str(self):
            raise OSError("disk full")
        return real_rename(self, target)

    monkeypatch.setattr(Path, "rename", rename)

    result = _notes_force_run(make_notes_service)

    assert not result.ok
    assert (out / "study.pdf").read_bytes() == b"%PDF old"


@pytest.mark.parametrize("req", ["PDF-19"])
def test_notes_force_cli_prints_pdf_warning(req, use_notes_service, workdir):
    from typer.testing import CliRunner

    from youtube_notes.cli import app

    _seed_pdf(workdir)
    use_notes_service(FakeLlmClient([topics_reply(topic()), summary_reply()]))

    result = CliRunner().invoke(app, ["notes", WATCH_URL, "--force"])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}/notes.md\n"
    assert result.stderr == PDF_WARNING + "\n"


def _seed_cached_pack(workdir, **fields):
    from conftest import seed_pack

    seed_ingest(workdir)
    fields.setdefault("model", "fixture-model")
    return seed_pack(workdir, **fields)


@pytest.mark.parametrize("req", ["REL-08"])
def test_notes_reuses_pack_when_model_and_language_match(
    req, make_notes_service, workdir
):
    out = _seed_cached_pack(workdir)
    (out / "notes.md").write_text("# cached notes\n")
    before = (out / "study_pack.json").read_bytes()
    llm = FakeLlmClient([])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    assert (out / "study_pack.json").read_bytes() == before
    assert (out / "notes.md").read_text() == "# cached notes\n"
    assert llm.requests == []


@pytest.mark.parametrize("req", ["REL-09"])
def test_notes_cache_hit_prints_notes_path_and_makes_no_request(
    req, make_notes_service, workdir
):
    _seed_cached_pack(workdir)
    llm = FakeLlmClient([])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    assert result.output_path == f"./output/{VIDEO_ID}/notes.md"
    assert llm.requests == []


@pytest.mark.parametrize("req", ["REL-10"])
def test_notes_cache_hit_rewrites_missing_markdown(req, make_notes_service, workdir):
    out = _seed_cached_pack(workdir)
    notes = out / "notes.md"
    if notes.exists():
        notes.unlink()
    llm = FakeLlmClient([])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    assert notes.is_file()
    assert "Intro to Graphs" in notes.read_text()
    assert llm.requests == []


@pytest.mark.parametrize("req", ["REL-12"])
def test_notes_success_stores_model_name(req, make_notes_service, workdir):
    seed_ingest(workdir)
    llm = FakeLlmClient([topics_reply(topic()), summary_reply()])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    pack = json.loads((workdir / "output" / VIDEO_ID / "study_pack.json").read_text())
    assert result.ok
    assert pack["model"] == "fixture-model"


@pytest.mark.parametrize("req", ["REL-42"])
def test_failed_notes_refresh_leaves_previous_pack_and_notes(
    req, make_notes_service, workdir, monkeypatch
):
    out = _seed_cached_pack(workdir)
    (out / "notes.md").write_text("old notes")
    pack_before = (out / "study_pack.json").read_bytes()
    _fail_placing_notes_md(monkeypatch)
    llm = FakeLlmClient([topics_reply(topic()), summary_reply()])

    result = make_notes_service(llm).run(WATCH_URL, force=True)

    assert not result.ok
    assert (out / "study_pack.json").read_bytes() == pack_before
    assert (out / "notes.md").read_text() == "old notes"


@pytest.mark.parametrize("req", ["REL-44"])
def test_notes_sends_no_extra_validation_retry(req, make_notes_service, workdir):
    seed_ingest(workdir)
    bad = LlmReply(content="nope", finish_reason="stop")
    llm = FakeLlmClient([bad, bad, topics_reply(topic()), summary_reply()])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert len(llm.requests) == 2


@pytest.mark.parametrize("req", ["REL-45"])
def test_notes_miss_without_api_key_makes_no_request(
    req, make_notes_service, workdir
):
    seed_ingest(workdir)
    llm = FakeLlmClient([])

    result = make_notes_service(llm, api_key=None).run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        "Set OPENAI_API_KEY (any value for local servers such as Ollama)"
    )
    assert llm.requests == []
    assert not (workdir / "output" / VIDEO_ID / "study_pack.json").exists()


@pytest.mark.parametrize("model", [None, "other-model"])
@pytest.mark.parametrize("req", ["REL-11"])
def test_notes_regenerates_when_model_is_missing_or_different(
    req, model, make_notes_service, workdir
):
    from conftest import seed_pack

    seed_ingest(workdir)
    fields = {} if model is None else {"model": model}
    out = seed_pack(workdir, summary="Old summary.", **fields)
    llm = FakeLlmClient([topics_reply(topic()), summary_reply("New summary.")])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    pack = json.loads((out / "study_pack.json").read_text())
    assert result.ok
    assert pack["summary"] == "New summary."
    assert pack["model"] == "fixture-model"
    assert llm.requests


@pytest.mark.parametrize("req", ["REL-13"])
def test_notes_force_regenerates_a_matching_pack(req, make_notes_service, workdir):
    out = _seed_cached_pack(workdir, summary="Cached summary.")
    llm = FakeLlmClient([topics_reply(topic()), summary_reply("Fresh summary.")])

    result = make_notes_service(llm).run(WATCH_URL, force=True)

    pack = json.loads((out / "study_pack.json").read_text())
    assert result.ok
    assert pack["summary"] == "Fresh summary."
    assert llm.requests


@pytest.mark.parametrize("req", ["REL-14"])
def test_notes_refresh_drops_recall_and_pdf_and_warns(
    req, make_notes_service, workdir
):
    from conftest import card, quiz

    out = _seed_cached_pack(
        workdir, flashcards=[card()], quizzes=[quiz()]
    )
    (out / "recall.md").write_text("old recall")
    (out / "study.pdf").write_bytes(b"%PDF old")
    llm = FakeLlmClient([topics_reply(topic()), summary_reply()])

    result = make_notes_service(llm).run(WATCH_URL, force=True)

    pack = json.loads((out / "study_pack.json").read_text())
    assert result.ok
    assert pack["flashcards"] == []
    assert pack["quizzes"] == []
    assert not (out / "recall.md").exists()
    assert not (out / "study.pdf").exists()
    assert result.warnings == [
        f"Warning: removed recall items for {VIDEO_ID}; "
        f"run youtube-notes recall {WATCH_URL} to regenerate",
        PDF_WARNING,
    ]


@pytest.mark.parametrize(
    "contents",
    ["old pack", '{"topics": []}'],
)
@pytest.mark.parametrize("req", ["REL-15"])
def test_notes_invalid_pack_exits_without_regenerating(
    req, contents, make_notes_service, workdir
):
    out = seed_ingest(workdir)
    (out / "study_pack.json").write_text(contents)
    (out / "notes.md").write_text("old notes")
    llm = FakeLlmClient([])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        f"Study notes for video {VIDEO_ID} are invalid; "
        f"run youtube-notes notes {WATCH_URL} --refresh"
    )
    assert llm.requests == []
    assert (out / "study_pack.json").read_text() == contents
    assert (out / "notes.md").read_text() == "old notes"


@pytest.mark.parametrize("req", ["REL-48"])
def test_notes_regenerates_when_pack_language_differs_from_transcript(
    req, make_notes_service, workdir
):
    from conftest import seed_pack

    seed_ingest(workdir, language_code="pt")
    out = seed_pack(
        workdir, language_code="en", model="fixture-model", summary="English notes."
    )
    llm = FakeLlmClient([topics_reply(topic()), summary_reply("Notas novas.")])

    result = make_notes_service(llm).run(WATCH_URL, force=False)

    pack = json.loads((out / "study_pack.json").read_text())
    assert result.ok
    assert pack["language_code"] == "pt"
    assert pack["summary"] == "Notas novas."
    assert llm.requests


@pytest.mark.parametrize("req", ["REL-50"])
def test_notes_requires_model_before_a_cache_hit(req, make_notes_service, workdir):
    out = _seed_cached_pack(workdir, summary="Cached summary.")
    before = (out / "study_pack.json").read_bytes()
    llm = FakeLlmClient([])

    result = make_notes_service(llm, model=None).run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == "Set YOUTUBE_NOTES_MODEL to the model name"
    assert (out / "study_pack.json").read_bytes() == before
    assert llm.requests == []


@pytest.mark.parametrize("req", ["REL-51"])
def test_notes_cache_hit_succeeds_without_an_api_key(
    req, make_notes_service, workdir
):
    out = _seed_cached_pack(workdir)
    before = (out / "study_pack.json").read_bytes()
    llm = FakeLlmClient([])

    result = make_notes_service(llm, api_key=None).run(WATCH_URL, force=False)

    assert result.ok
    assert result.output_path == f"./output/{VIDEO_ID}/notes.md"
    assert (out / "study_pack.json").read_bytes() == before
    assert llm.requests == []
