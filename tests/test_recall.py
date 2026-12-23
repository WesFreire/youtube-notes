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


def _rejects(make_recall_service, workdir, reply_kwargs, topics=None):
    out = seed_pack(workdir, topics=topics)
    before = (out / "study_pack.json").read_bytes()
    llm = FakeLlmClient([recall_reply(**reply_kwargs), recall_reply(**reply_kwargs)])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert (out / "study_pack.json").read_bytes() == before
    assert not (out / "recall.md").exists()


@pytest.mark.parametrize(
    "bad_card",
    [
        {"prompt": "What?", "start": 1.36},
        {"answer": "Nodes.", "start": 1.36},
        {"prompt": "What?", "answer": "Nodes."},
        {"prompt": "   ", "answer": "Nodes.", "start": 1.36},
        {"prompt": "What?", "answer": "", "start": 1.36},
    ],
)
@pytest.mark.parametrize("req", ["RECALL-05"])
def test_rejects_flashcard_missing_prompt_answer_or_start(
    req, bad_card, make_recall_service, workdir
):
    _rejects(make_recall_service, workdir, {"flashcards": [bad_card]})


@pytest.mark.parametrize("req", ["RECALL-05"])
def test_accepts_flashcard_with_prompt_answer_and_start(req, make_recall_service, workdir):
    out = seed_pack(workdir)
    llm = FakeLlmClient([recall_reply(flashcards=[card("Define a graph.", 1.36, "A set.")])])

    assert make_recall_service(llm).run(WATCH_URL, force=False).ok
    pack = json.loads((out / "study_pack.json").read_text())
    assert pack["flashcards"] == [card("Define a graph.", 1.36, "A set.")]


@pytest.mark.parametrize(
    "bad_quiz",
    [
        quiz(choices=["Nodes", "Edges"]),
        quiz(choices=["Nodes", "Edges", " Nodes "]),
        quiz(choices=["Nodes", "Edges", "  "]),
        quiz(correct_index=3),
        quiz(correct_index=-1),
        quiz(stem="  "),
        quiz(explanation=""),
        {k: v for k, v in quiz().items() if k != "start"},
        {k: v for k, v in quiz().items() if k != "correct_index"},
    ],
)
@pytest.mark.parametrize("req", ["RECALL-06"])
def test_rejects_quiz_with_bad_choices_index_or_fields(
    req, bad_quiz, make_recall_service, workdir
):
    _rejects(make_recall_service, workdir, {"quizzes": [bad_quiz]})


@pytest.mark.parametrize("correct_index", [0, 3])
@pytest.mark.parametrize("req", ["RECALL-06"])
def test_accepts_quiz_with_three_or_more_unique_choices(
    req, correct_index, make_recall_service, workdir
):
    out = seed_pack(workdir)
    item = quiz(choices=["A graph", "A tree", "A list", "A map"], correct_index=correct_index)
    llm = FakeLlmClient([recall_reply(quizzes=[item])])

    assert make_recall_service(llm).run(WATCH_URL, force=False).ok
    pack = json.loads((out / "study_pack.json").read_text())
    assert pack["quizzes"] == [item]


@pytest.mark.parametrize(
    "reply_kwargs",
    [
        {"flashcards": [card(start=1.36), card("Late?", 2.0)]},
        {"quizzes": [quiz(start=1.36), quiz("Late?", 2.0)]},
    ],
)
@pytest.mark.parametrize("req", ["RECALL-07"])
def test_rejects_start_that_matches_no_topic(
    req, reply_kwargs, make_recall_service, workdir
):
    _rejects(make_recall_service, workdir, reply_kwargs)


@pytest.mark.parametrize("req", ["RECALL-11"])
def test_flashcards_and_quizzes_listed_by_ascending_start(req, make_recall_service, workdir):
    topics = [topic("Graphs", 1.36), topic("Trees", 30.5)]
    out = seed_pack(workdir, topics=topics)
    llm = FakeLlmClient([
        recall_reply(
            flashcards=[card("Tree?", 30.5), card("Graph?", 1.36), card("Leaf?", 30.5)],
            quizzes=[quiz("Tree q", 30.5), quiz("Graph q", 1.36)],
        )
    ])

    assert make_recall_service(llm).run(WATCH_URL, force=False).ok

    pack = json.loads((out / "study_pack.json").read_text())
    assert [c["prompt"] for c in pack["flashcards"]] == ["Graph?", "Tree?", "Leaf?"]
    assert [q["stem"] for q in pack["quizzes"]] == ["Graph q", "Tree q"]
