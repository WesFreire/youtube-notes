import json

import pytest

from conftest import (
    seed_ingest,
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


@pytest.mark.parametrize("language", ["pt", "en"])
@pytest.mark.parametrize("req", ["RECALL-08"])
def test_request_uses_pack_language(req, language, make_recall_service, workdir):
    seed_pack(workdir, language_code=language)
    llm = FakeLlmClient([recall_reply()])

    make_recall_service(llm).run(WATCH_URL, force=False)

    system = llm.requests[0][0]["content"]
    assert f"Write every field in the language with code `{language}`." in system


@pytest.mark.parametrize(
    "reply_kwargs",
    [
        {"flashcards": [card("Graph?", 1.36)], "quizzes": [quiz("G", 1.36), quiz("T", 30.5)]},
        {"flashcards": [card("Graph?", 1.36), card("Tree?", 30.5)], "quizzes": [quiz("G", 1.36)]},
    ],
)
@pytest.mark.parametrize("req", ["RECALL-09"])
def test_rejects_topic_without_a_card_or_quiz(req, reply_kwargs, make_recall_service, workdir):
    _rejects(
        make_recall_service,
        workdir,
        reply_kwargs,
        topics=[topic("Graphs", 1.36), topic("Trees", 30.5)],
    )


@pytest.mark.parametrize("req", ["RECALL-09"])
def test_every_topic_has_a_card_and_a_quiz(req, make_recall_service, workdir):
    out = seed_pack(workdir, topics=[topic("Graphs", 1.36), topic("Trees", 30.5)])
    llm = FakeLlmClient([
        recall_reply(
            flashcards=[card("Graph?", 1.36), card("Tree?", 30.5)],
            quizzes=[quiz("G", 1.36), quiz("T", 30.5)],
        )
    ])

    assert make_recall_service(llm).run(WATCH_URL, force=False).ok

    pack = json.loads((out / "study_pack.json").read_text())
    for start in (1.36, 30.5):
        assert any(c["start"] == start for c in pack["flashcards"])
        assert any(q["start"] == start for q in pack["quizzes"])


@pytest.mark.parametrize("req", ["RECALL-10"])
def test_recall_md_layout_questions_then_answers(req, make_recall_service, workdir):
    out = seed_pack(workdir, topics=[topic("Graphs", 1.36), topic("Late", 3725.9)])
    llm = FakeLlmClient([
        recall_reply(
            flashcards=[card("What is a graph?", 1.36, "Nodes and edges."),
                        card("Arrays [part 1] a\\b?", 3725.9, "Lists.")],
            quizzes=[quiz("A graph has?", 1.36, correct_index=0),
                     quiz("Late topic?", 3725.9,
                          choices=["One", "Two", "Three"], correct_index=2,
                          explanation="It is three.")],
        )
    ])

    assert make_recall_service(llm).run(WATCH_URL, force=False).ok

    link1 = f"[0:01](https://youtu.be/{VIDEO_ID}?t=1)"
    link2 = f"[1:02:05](https://youtu.be/{VIDEO_ID}?t=3725)"
    assert (out / "recall.md").read_text() == (
        "# Intro to Graphs\n\n"
        f"[{WATCH_URL}]({WATCH_URL})\n\n"
        "## Flashcards\n\n"
        f"1. What is a graph? {link1}\n"
        f"2. Arrays \\[part 1\\] a\\\\b? {link2}\n\n"
        "## Quiz\n\n"
        f"1. A graph has? {link1}\n\n"
        "- A. Nodes and edges\n- B. Only nodes\n- C. Only weights\n\n"
        f"2. Late topic? {link2}\n\n"
        "- A. One\n- B. Two\n- C. Three\n\n"
        "## Answers\n\n"
        "### Flashcards\n\n"
        "1. Nodes and edges.\n2. Lists.\n\n"
        "### Quiz\n\n"
        "1. A. Nodes and edges — Graphs link nodes with edges.\n"
        "2. C. Three — It is three.\n"
    )


@pytest.mark.parametrize("req", ["RECALL-10"])
def test_question_sections_hold_no_answers(req, make_recall_service, workdir):
    out = seed_pack(workdir)
    llm = FakeLlmClient([
        recall_reply(
            flashcards=[card("What is a graph?", 1.36, "SECRET-ANSWER")],
            quizzes=[quiz("A graph has?", 1.36, explanation="SECRET-WHY")],
        )
    ])

    make_recall_service(llm).run(WATCH_URL, force=False)

    questions, answers = (out / "recall.md").read_text().split("## Answers")
    assert "SECRET-ANSWER" not in questions
    assert "SECRET-WHY" not in questions
    assert "SECRET-ANSWER" in answers and "SECRET-WHY" in answers


def _bad_replies():
    from youtube_notes.notes.llm import LlmReply

    return [
        LlmReply(content="not json", finish_reason="stop"),
        recall_reply(quizzes=[quiz(choices=["A", "B"])]),
        recall_reply(flashcards=[card(start=9.0)]),
        recall_reply(quizzes=[]),
        recall_reply(finish_reason="length"),
    ]


@pytest.mark.parametrize("bad", range(5))
@pytest.mark.parametrize("req", ["RECALL-12"])
def test_invalid_reply_is_retried_once_with_the_error(
    req, bad, make_recall_service, workdir
):
    out = seed_pack(workdir)
    first = _bad_replies()[bad]
    llm = FakeLlmClient([first, recall_reply()])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    assert len(llm.requests) == 2
    retry = llm.requests[1]
    assert retry[:2] == llm.requests[0]
    assert retry[2] == {"role": "assistant", "content": first.content}
    assert retry[3]["role"] == "user"
    assert retry[3]["content"].startswith("Your reply was invalid: ")
    assert json.loads((out / "study_pack.json").read_text())["flashcards"] == [card()]


@pytest.mark.parametrize("bad", range(5))
@pytest.mark.parametrize("req", ["RECALL-13"])
def test_second_invalid_reply_fails_and_writes_nothing(
    req, bad, make_recall_service, workdir
):
    out = seed_pack(workdir)
    before = (out / "study_pack.json").read_bytes()
    llm = FakeLlmClient([_bad_replies()[bad], _bad_replies()[bad]])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        f"The model returned invalid recall items for video {VIDEO_ID}"
    )
    assert len(llm.requests) == 2
    assert (out / "study_pack.json").read_bytes() == before
    assert not (out / "recall.md").exists()


def _three_topics():
    return [topic("Graphs", 1.36), topic("Trees", 30.5), topic("Heaps", 61.0)]


@pytest.mark.parametrize("req", ["RECALL-27"])
def test_batch_topics_keeps_every_topic_once_in_order(req):
    from youtube_notes.notes.models import Topic
    from youtube_notes.recall.batches import batch_topics

    topics = [Topic.model_validate(t) for t in _three_topics()]
    big = Topic.model_validate(topic("Big", 90.0, explanation="x" * 500))
    size = len(json.dumps(topics[0].model_dump(), ensure_ascii=False)) + 2

    assert batch_topics(topics, limit=10_000) == [topics]
    assert batch_topics(topics, limit=size) == [[t] for t in topics]
    assert batch_topics(topics, limit=2 * size + 4) == [topics[:2], topics[2:]]
    assert batch_topics([big] + topics, limit=size * 2 + 4) == [[big], topics[:2], topics[2:]]


@pytest.mark.parametrize("req", ["RECALL-27"])
def test_long_pack_is_batched_and_merged_in_order(req, make_recall_service, workdir):
    out = seed_pack(workdir, topics=_three_topics())
    llm = FakeLlmClient([
        recall_reply([card("G?", 1.36)], [quiz("G", 1.36)]),
        recall_reply([card("T?", 30.5)], [quiz("T", 30.5)]),
        recall_reply([card("H?", 61.0)], [quiz("H", 61.0)]),
    ])

    result = make_recall_service(llm, batch_limit=1).run(WATCH_URL, force=False)

    assert result.ok
    assert len(llm.requests) == 3
    for request, title in zip(llm.requests, ["Graphs", "Trees", "Heaps"]):
        sent = request[-1]["content"]
        assert f'"title": "{title}"' in sent
        assert sent.count('"title": ') == 1
    pack = json.loads((out / "study_pack.json").read_text())
    assert [c["prompt"] for c in pack["flashcards"]] == ["G?", "T?", "H?"]
    assert [q["stem"] for q in pack["quizzes"]] == ["G", "T", "H"]


@pytest.mark.parametrize("req", ["RECALL-28"])
def test_failed_batch_fails_the_run_and_writes_nothing(req, make_recall_service, workdir):
    out = seed_pack(workdir, topics=_three_topics())
    before = (out / "study_pack.json").read_bytes()
    bad = recall_reply([card("T?", 1.36)], [quiz("T", 1.36)])
    llm = FakeLlmClient([
        recall_reply([card("G?", 1.36)], [quiz("G", 1.36)]),
        bad,
        bad,
        recall_reply([card("H?", 61.0)], [quiz("H", 61.0)]),
    ])

    result = make_recall_service(llm, batch_limit=1).run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        f"The model returned invalid recall items for video {VIDEO_ID}"
    )
    assert len(llm.requests) == 3
    assert (out / "study_pack.json").read_bytes() == before
    assert not (out / "recall.md").exists()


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
        (LlmFailed("Model is not supported"),
         "The model provider returned an error: Model is not supported"),
    ]


@pytest.mark.parametrize("case", range(5))
@pytest.mark.parametrize("req", ["RECALL-25"])
def test_provider_error_fails_with_its_message_and_writes_nothing(
    req, case, make_recall_service, workdir
):
    error, message = _provider_errors()[case]
    out = seed_pack(workdir, topics=_three_topics())
    before = (out / "study_pack.json").read_bytes()
    llm = FakeLlmClient([recall_reply([card("G?", 1.36)], [quiz("G", 1.36)]), error])

    result = make_recall_service(llm, batch_limit=1).run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == message
    assert len(llm.requests) == 2
    assert (out / "study_pack.json").read_bytes() == before
    assert not (out / "recall.md").exists()


class _NoModel:
    def __init__(self):
        self.calls = 0

    def __call__(self):
        self.calls += 1
        raise AssertionError("no model client may be built")


def _service_without_model(workdir):
    from youtube_notes.ingest.store import TranscriptStore
    from youtube_notes.recall.service import RecallService
    from youtube_notes.recall.store import RecallStore

    root = workdir / "output"
    factory = _NoModel()
    return RecallService(llm_factory=factory, store=RecallStore(root, TranscriptStore(root))), factory


@pytest.mark.parametrize("make_output", [False, True])
@pytest.mark.parametrize("req", ["RECALL-14"])
def test_missing_study_pack_fails_without_request(req, make_output, workdir):
    url = f"https://youtu.be/{VIDEO_ID}?si=share123"
    if make_output:
        (workdir / "output" / VIDEO_ID).mkdir(parents=True)
    service, factory = _service_without_model(workdir)

    result = service.run(url, force=False)

    assert not result.ok
    assert result.error_message == (
        f"No study notes found for video {VIDEO_ID}; run youtube-notes notes {url} first"
    )
    assert factory.calls == 0


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        '{"video_id": "x"}',
        json.dumps({
            "video_id": VIDEO_ID, "title": "T", "source_url": WATCH_URL,
            "language_code": "en", "summary": "S", "takeaways": ["K"], "topics": [],
        }),
    ],
)
@pytest.mark.parametrize("req", ["RECALL-15"])
def test_invalid_study_pack_fails_without_request(req, content, workdir):
    out = seed_pack(workdir)
    (out / "study_pack.json").write_text(content)
    service, factory = _service_without_model(workdir)

    result = service.run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        f"Study notes for video {VIDEO_ID} are invalid; "
        f"run youtube-notes notes {WATCH_URL} --refresh"
    )
    assert factory.calls == 0
    assert (out / "study_pack.json").read_text() == content


@pytest.mark.parametrize("outcome", ["success", "invalid", "provider"])
@pytest.mark.parametrize("req", ["RECALL-19"])
def test_ingest_files_and_notes_md_stay_byte_identical(
    req, outcome, make_recall_service, workdir
):
    from youtube_notes.notes.llm import LlmTimeout

    out = seed_pack(workdir)
    names = ("transcript.json", "metadata.json", "notes.md")
    before = {n: (out / n).read_bytes() for n in names}
    replies = {
        "success": [recall_reply()],
        "invalid": [recall_reply(quizzes=[]), recall_reply(quizzes=[])],
        "provider": [LlmTimeout()],
    }[outcome]

    make_recall_service(FakeLlmClient(replies)).run(WATCH_URL, force=False)

    assert {n: (out / n).read_bytes() for n in names} == before


@pytest.mark.parametrize(
    "url",
    ["not a url", "https://vimeo.com/123456789", "https://www.youtube.com/playlist?list=PL1"],
)
@pytest.mark.parametrize("req", ["RECALL-24"])
def test_invalid_url_fails_without_request(req, url, workdir):
    service, factory = _service_without_model(workdir)

    result = service.run(url, force=False)

    assert not result.ok
    assert result.error_message == "Invalid YouTube video URL"
    assert factory.calls == 0


def _seed_old_recall(workdir, with_lists=True, with_md=True, ingest=False):
    if ingest:
        seed_ingest(workdir)
    fields = {"flashcards": [card("Old?", 1.36)], "quizzes": [quiz("Old", 1.36)]} if with_lists else {}
    out = seed_pack(workdir, **fields)
    if with_md:
        (out / "recall.md").write_text("old recall")
    return out


@pytest.mark.parametrize(
    "with_lists,with_md", [(True, True), (True, False), (False, True)]
)
@pytest.mark.parametrize("req", ["RECALL-16"])
def test_existing_recall_without_force_refuses_without_request(
    req, with_lists, with_md, make_recall_service, workdir
):
    out = _seed_old_recall(workdir, with_lists, with_md)
    llm = FakeLlmClient([recall_reply([card("New?", 1.36)], [quiz("New", 1.36)])])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    pack = json.loads((out / "study_pack.json").read_text())
    assert result.ok
    assert [c["prompt"] for c in pack["flashcards"]] == ["New?"]
    assert "New?" in (out / "recall.md").read_text()
    assert llm.requests


@pytest.mark.parametrize("req", ["RECALL-16"])
def test_empty_recall_lists_do_not_count_as_existing(req, make_recall_service, workdir):
    seed_pack(workdir, flashcards=[], quizzes=[])
    llm = FakeLlmClient([recall_reply()])

    assert make_recall_service(llm).run(WATCH_URL, force=False).ok


@pytest.mark.parametrize("req", ["RECALL-17"])
def test_force_replaces_recall_lists_and_markdown(req, make_recall_service, workdir):
    out = _seed_old_recall(workdir)
    llm = FakeLlmClient([recall_reply([card("New?", 1.36)], [quiz("New", 1.36)])])

    result = make_recall_service(llm).run(WATCH_URL, force=True)

    assert result.ok
    pack = json.loads((out / "study_pack.json").read_text())
    assert [c["prompt"] for c in pack["flashcards"]] == ["New?"]
    assert [q["stem"] for q in pack["quizzes"]] == ["New"]
    assert "New?" in (out / "recall.md").read_text()
    assert "Old?" not in (out / "recall.md").read_text()


def _fail_placing_recall_md(monkeypatch):
    from pathlib import Path

    real_rename = Path.rename

    def rename(self, target):
        if Path(target).name == "recall.md" and ".recall-tmp-" in str(self):
            raise OSError("disk full")
        return real_rename(self, target)

    monkeypatch.setattr(Path, "rename", rename)


@pytest.mark.parametrize("req", ["RECALL-18"])
def test_failure_while_publishing_keeps_previous_pack_and_recall(
    req, make_recall_service, workdir, monkeypatch
):
    out = _seed_old_recall(workdir)
    pack_before = (out / "study_pack.json").read_bytes()
    _fail_placing_recall_md(monkeypatch)
    llm = FakeLlmClient([recall_reply([card("New?", 1.36)], [quiz("New", 1.36)])])

    result = make_recall_service(llm).run(WATCH_URL, force=True)

    assert not result.ok
    assert result.error_message == "Recall generation failed"
    assert (out / "study_pack.json").read_bytes() == pack_before
    assert (out / "recall.md").read_text() == "old recall"
    assert sorted(p.name for p in out.iterdir()) == [
        "metadata.json", "notes.md", "recall.md", "study_pack.json", "transcript.json"
    ]


@pytest.mark.parametrize("req", ["RECALL-18"])
def test_failure_while_publishing_leaves_no_new_recall(
    req, make_recall_service, workdir, monkeypatch
):
    out = seed_pack(workdir)
    pack_before = (out / "study_pack.json").read_bytes()
    _fail_placing_recall_md(monkeypatch)
    llm = FakeLlmClient([recall_reply()])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert (out / "study_pack.json").read_bytes() == pack_before
    assert sorted(p.name for p in out.iterdir()) == [
        "metadata.json", "notes.md", "study_pack.json", "transcript.json"
    ]


def _notes_force(make_notes_service, workdir, monkeypatch=None):
    from conftest import summary_reply, topic, topics_reply

    llm = FakeLlmClient([topics_reply(topic()), summary_reply()])
    return make_notes_service(llm).run(WATCH_URL, force=True)


RECALL_WARNING = (
    f"Warning: removed recall items for {VIDEO_ID}; "
    f"run youtube-notes recall {WATCH_URL} to regenerate"
)


@pytest.mark.parametrize(
    "with_lists,with_md", [(True, True), (True, False), (False, True)]
)
@pytest.mark.parametrize("req", ["RECALL-22"])
def test_notes_force_drops_recall_and_warns(
    req, with_lists, with_md, make_notes_service, workdir
):
    out = _seed_old_recall(workdir, with_lists, with_md, ingest=True)

    result = _notes_force(make_notes_service, workdir)

    assert result.ok
    pack = json.loads((out / "study_pack.json").read_text())
    assert pack["flashcards"] == [] and pack["quizzes"] == []
    assert not (out / "recall.md").exists()
    assert result.warnings == [RECALL_WARNING]


@pytest.mark.parametrize("req", ["RECALL-22"])
def test_notes_force_without_recall_has_no_warning(req, make_notes_service, workdir):
    seed_ingest(workdir)
    seed_pack(workdir)

    result = _notes_force(make_notes_service, workdir)

    assert result.ok
    assert result.warnings == []


@pytest.mark.parametrize("req", ["RECALL-22"])
def test_notes_force_failure_restores_recall(
    req, make_notes_service, workdir, monkeypatch
):
    from pathlib import Path

    out = _seed_old_recall(workdir, ingest=True)
    pack_before = (out / "study_pack.json").read_bytes()
    real_rename = Path.rename

    def rename(self, target):
        if Path(target).name == "notes.md" and ".notes-tmp-" in str(self):
            raise OSError("disk full")
        return real_rename(self, target)

    monkeypatch.setattr(Path, "rename", rename)

    result = _notes_force(make_notes_service, workdir)

    assert not result.ok
    assert (out / "study_pack.json").read_bytes() == pack_before
    assert (out / "recall.md").read_text() == "old recall"


PDF_WARNING = (
    f"Warning: removed PDF for {VIDEO_ID}; run youtube-notes export {WATCH_URL} to regenerate"
)


def _seed_recall_with_pdf(workdir):
    out = seed_pack(workdir, flashcards=[card("Old?", 1.36)], quizzes=[quiz("Old", 1.36)])
    (out / "recall.md").write_text("old recall")
    (out / "study.pdf").write_bytes(b"%PDF old")
    return out


@pytest.mark.parametrize("req", ["PDF-20"])
def test_recall_force_removes_pdf_and_warns(req, make_recall_service, workdir):
    out = _seed_recall_with_pdf(workdir)
    llm = FakeLlmClient([recall_reply([card("New?", 1.36)], [quiz("New", 1.36)])])

    result = make_recall_service(llm).run(WATCH_URL, force=True)

    assert result.ok
    assert not (out / "study.pdf").exists()
    assert result.warnings == [PDF_WARNING]
    assert not [p for p in out.iterdir() if p.name.startswith(".recall-")]


@pytest.mark.parametrize("req", ["PDF-20"])
def test_recall_force_without_pdf_has_no_warning(req, make_recall_service, workdir):
    out = _seed_recall_with_pdf(workdir)
    (out / "study.pdf").unlink()
    llm = FakeLlmClient([recall_reply()])

    result = make_recall_service(llm).run(WATCH_URL, force=True)

    assert result.ok
    assert result.warnings == []


def _seed_cached_recall(workdir, **fields):
    from conftest import seed_recall_pack

    fields.setdefault("recall_model", "fixture-model")
    out = seed_recall_pack(workdir, **fields)
    (out / "recall.md").write_text("# cached recall\n")
    return out


@pytest.mark.parametrize("req", ["REL-16"])
def test_recall_reuses_items_when_recall_model_matches(
    req, make_recall_service, workdir
):
    out = _seed_cached_recall(workdir)
    before = (out / "study_pack.json").read_bytes()
    llm = FakeLlmClient([])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    assert (out / "study_pack.json").read_bytes() == before
    assert (out / "recall.md").read_text() == "# cached recall\n"
    assert llm.requests == []


@pytest.mark.parametrize("req", ["REL-17"])
def test_recall_cache_hit_prints_recall_path_and_makes_no_request(
    req, make_recall_service, workdir
):
    _seed_cached_recall(workdir)
    llm = FakeLlmClient([])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    assert result.output_path == f"./output/{VIDEO_ID}/recall.md"
    assert llm.requests == []


@pytest.mark.parametrize("req", ["REL-21"])
def test_recall_success_stores_recall_model_and_keeps_notes_model(
    req, make_recall_service, workdir
):
    out = seed_pack(workdir, model="notes-model")
    llm = FakeLlmClient([recall_reply()])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    pack = json.loads((out / "study_pack.json").read_text())
    assert result.ok
    assert pack["recall_model"] == "fixture-model"
    assert pack["model"] == "notes-model"


@pytest.mark.parametrize("req", ["REL-39"])
def test_recall_cache_hit_rewrites_missing_markdown(
    req, make_recall_service, workdir
):
    out = _seed_cached_recall(workdir)
    recall_md = out / "recall.md"
    recall_md.unlink()
    llm = FakeLlmClient([])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    assert result.ok
    assert recall_md.is_file()
    assert "What is a graph?" in recall_md.read_text()
    assert llm.requests == []


@pytest.mark.parametrize("req", ["REL-24"])
def test_recall_force_drops_pdf_and_warns(req, make_recall_service, workdir):
    out = _seed_recall_with_pdf(workdir)
    llm = FakeLlmClient([recall_reply([card("New?", 1.36)], [quiz("New", 1.36)])])

    result = make_recall_service(llm).run(WATCH_URL, force=True)

    assert result.ok
    assert not (out / "study.pdf").exists()
    assert result.warnings == [PDF_WARNING]


@pytest.mark.parametrize("req", ["PDF-20"])
def test_recall_force_failure_restores_pdf(req, make_recall_service, workdir, monkeypatch):
    out = _seed_recall_with_pdf(workdir)
    _fail_placing_recall_md(monkeypatch)
    llm = FakeLlmClient([recall_reply()])

    result = make_recall_service(llm).run(WATCH_URL, force=True)

    assert not result.ok
    assert (out / "study.pdf").read_bytes() == b"%PDF old"
    assert (out / "recall.md").read_text() == "old recall"


@pytest.mark.parametrize("recall_model", [None, "other-model"])
@pytest.mark.parametrize("req", ["REL-18"])
def test_recall_regenerates_when_recall_model_is_missing_or_different(
    req, recall_model, make_recall_service, workdir
):
    fields = {"flashcards": [card("Old?", 1.36)], "quizzes": [quiz("Old", 1.36)]}
    if recall_model is not None:
        fields["recall_model"] = recall_model
    out = seed_pack(workdir, **fields)
    (out / "recall.md").write_text("old recall")
    llm = FakeLlmClient([recall_reply([card("New?", 1.36)], [quiz("New", 1.36)])])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    pack = json.loads((out / "study_pack.json").read_text())
    assert result.ok
    assert [c["prompt"] for c in pack["flashcards"]] == ["New?"]
    assert pack["recall_model"] == "fixture-model"
    assert llm.requests


@pytest.mark.parametrize(
    "content",
    ["not json", '{"topics": []}'],
)
@pytest.mark.parametrize("req", ["REL-19"])
def test_recall_invalid_pack_exits_without_regenerating(
    req, content, make_recall_service, workdir
):
    out = seed_pack(workdir)
    (out / "study_pack.json").write_text(content)
    llm = FakeLlmClient([])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        f"Study notes for video {VIDEO_ID} are invalid; "
        f"run youtube-notes notes {WATCH_URL} --refresh"
    )
    assert llm.requests == []
    assert (out / "study_pack.json").read_text() == content


@pytest.mark.parametrize("req", ["REL-20"])
def test_recall_force_regenerates_matching_items(req, make_recall_service, workdir):
    out = _seed_cached_recall(workdir)
    llm = FakeLlmClient([recall_reply([card("New?", 1.36)], [quiz("New", 1.36)])])

    result = make_recall_service(llm).run(WATCH_URL, force=True)

    pack = json.loads((out / "study_pack.json").read_text())
    assert result.ok
    assert [c["prompt"] for c in pack["flashcards"]] == ["New?"]
    assert llm.requests


@pytest.mark.parametrize(
    "flashcards,quizzes",
    [([card()], []), ([], [quiz()]), ([], [])],
)
@pytest.mark.parametrize("req", ["REL-49"])
def test_recall_regenerates_partial_items(
    req, flashcards, quizzes, make_recall_service, workdir
):
    out = seed_pack(
        workdir,
        flashcards=flashcards,
        quizzes=quizzes,
        recall_model="fixture-model",
    )
    llm = FakeLlmClient([recall_reply([card("New?", 1.36)], [quiz("New", 1.36)])])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    pack = json.loads((out / "study_pack.json").read_text())
    assert result.ok
    assert [c["prompt"] for c in pack["flashcards"]] == ["New?"]
    assert [q["stem"] for q in pack["quizzes"]] == ["New"]
    assert llm.requests


@pytest.mark.parametrize("req", ["REL-43"])
def test_failed_recall_refresh_leaves_previous_items(
    req, make_recall_service, workdir, monkeypatch
):
    out = _seed_cached_recall(workdir)
    pack_before = (out / "study_pack.json").read_bytes()
    _fail_placing_recall_md(monkeypatch)
    llm = FakeLlmClient([recall_reply([card("New?", 1.36)], [quiz("New", 1.36)])])

    result = make_recall_service(llm).run(WATCH_URL, force=True)

    assert not result.ok
    assert (out / "study_pack.json").read_bytes() == pack_before
    assert (out / "recall.md").read_text() == "# cached recall\n"


@pytest.mark.parametrize("req", ["REL-44"])
def test_recall_sends_no_extra_validation_retry(req, make_recall_service, workdir):
    seed_pack(workdir)
    bad = recall_reply(quizzes=[])
    llm = FakeLlmClient([bad, bad, recall_reply()])

    result = make_recall_service(llm).run(WATCH_URL, force=False)

    assert not result.ok
    assert len(llm.requests) == 2


@pytest.mark.parametrize("req", ["REL-45"])
def test_recall_miss_without_api_key_makes_no_request(
    req, make_recall_service, workdir
):
    out = seed_pack(workdir)
    llm = FakeLlmClient([])

    result = make_recall_service(llm, api_key=None).run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        "Set OPENAI_API_KEY (any value for local servers such as Ollama)"
    )
    assert llm.requests == []
    assert not (out / "recall.md").exists()
