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
