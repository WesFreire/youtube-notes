import json

import pytest

from conftest import (
    VIDEO_ID,
    WATCH_URL,
    card,
    quiz,
    recall_reply,
    seed_pack,
    topic,
)
from fakes import FakeLlmClient
from youtube_notes.notes.models import StudyPack


@pytest.mark.parametrize("req", ["RECALL-01"])
def test_reads_saved_study_pack(req, make_recall_service, workdir):
    seed_pack(workdir, topics=[topic("Graphs", 1.36, explanation="Nodes and edges.")])
    llm = FakeLlmClient([recall_reply()])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    request = llm.requests[0][-1]["content"]
    assert "Graphs" in request
    assert "Nodes and edges." in request
    assert "1.36" in request


@pytest.mark.parametrize("req", ["RECALL-02"])
def test_success_writes_study_pack_and_recall_md(req, make_recall_service, workdir):
    out = seed_pack(workdir)
    llm = FakeLlmClient([recall_reply()])

    make_recall_service(llm).run(WATCH_URL, force=False)

    pack = json.loads((out / "study_pack.json").read_text())
    assert pack["flashcards"] == [card()]
    assert (out / "recall.md").is_file()


@pytest.mark.parametrize("req", ["RECALL-03"])
def test_success_returns_recall_path(req, make_recall_service, workdir):
    seed_pack(workdir)
    llm = FakeLlmClient([recall_reply()])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    assert result.output_path == f"./output/{VIDEO_ID}/recall.md"
    assert result.error_message is None


@pytest.mark.parametrize("req", ["RECALL-04"])
def test_pack_keeps_notes_fields_and_adds_recall_lists(req, make_recall_service, workdir):
    topics = [topic("Graphs", 1.36, key_concepts=["adjacency"])]
    out = seed_pack(workdir, topics=topics, language_code="pt")
    before = json.loads((out / "study_pack.json").read_text())
    llm = FakeLlmClient([recall_reply()])

    make_recall_service(llm).run(WATCH_URL, force=False)

    pack = json.loads((out / "study_pack.json").read_text())
    StudyPack.model_validate(pack)
    for key in (
        "video_id", "title", "source_url", "language_code",
        "summary", "takeaways", "topics",
    ):
        assert pack[key] == before[key]
    assert pack["flashcards"] == [card()]
    assert pack["quizzes"] == [quiz()]
