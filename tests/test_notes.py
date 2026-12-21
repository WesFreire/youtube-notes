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
