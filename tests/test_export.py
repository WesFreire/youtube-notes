import pytest

from conftest import VIDEO_ID, WATCH_URL, card, pdf_text, quiz, seed_pack, seed_recall_pack, topic


@pytest.mark.parametrize("req", ["PDF-01"])
def test_reads_saved_study_pack(req, make_export_service, workdir):
    out = seed_recall_pack(workdir, topics=[topic("Dijkstra paths", 1.36)])

    result = make_export_service().run(WATCH_URL, force=False)

    assert result.ok
    assert "Dijkstra paths" in pdf_text(out / "study.pdf")


@pytest.mark.parametrize("req", ["PDF-02"])
def test_success_writes_study_pdf(req, make_export_service, workdir):
    out = seed_recall_pack(workdir)

    make_export_service().run(WATCH_URL, force=False)

    assert (out / "study.pdf").is_file()
    assert (out / "study.pdf").stat().st_size > 0


@pytest.mark.parametrize("req", ["PDF-03"])
def test_success_returns_pdf_path(req, make_export_service, workdir):
    seed_recall_pack(workdir)

    result = make_export_service().run(WATCH_URL, force=False)

    assert result.ok
    assert result.output_path == f"./output/{VIDEO_ID}/study.pdf"
    assert result.error_message is None


@pytest.mark.parametrize("req", ["PDF-12"])
def test_export_makes_no_model_request(req, make_export_service, workdir, monkeypatch):
    import openai

    def refuse(*args, **kwargs):
        raise AssertionError("export must not build a model client")

    monkeypatch.setattr(openai, "OpenAI", refuse)
    monkeypatch.delenv("YOUTUBE_NOTES_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    seed_recall_pack(workdir)

    result = make_export_service().run(WATCH_URL, force=False)

    assert result.ok


def flat(text: str) -> str:
    return " ".join(text.split())


def rich_pack(workdir):
    topics = [
        topic(
            "Grafos e árvores",
            1.36,
            explanation="Nós e arestas — the Δ of a graph.",
            subtopics=[{"title": "Ciclos", "explanation": "Um caminho fechado."}],
            definitions=[{"term": "Vértice", "definition": "Um nó do grafo."}],
            key_concepts=["adjacência"],
            examples=["Mapa do metrô"],
        ),
        topic("Кратчайший путь", 3725.9, explanation="Алгоритм Дейкстры."),
    ]
    cards = [card("O que é um grafo?", 1.36, "Nós e arestas."), card("Что такое путь?", 3725.9, "Последовательность.")]
    quizzes = [
        quiz("Um grafo tem?", 1.36, choices=["Nós", "Pixels", "Bytes"], correct_index=0, explanation="Grafos ligam nós."),
        quiz("Путь это?", 3725.9, choices=["Список", "Цикл", "Ребро"], correct_index=1, explanation="Замкнутый путь."),
    ]
    return seed_recall_pack(
        workdir,
        topics=topics,
        flashcards=cards,
        quizzes=quizzes,
        title="Grafos: uma introdução",
        summary="Uma aula sobre grafos.",
        takeaways=["Grafos modelam ligações.", "Пути важны."],
    )


@pytest.mark.parametrize("req", ["PDF-04"])
def test_pdf_is_a4(req, make_export_service, workdir):
    from pypdf import PdfReader

    out = rich_pack(workdir)

    make_export_service().run(WATCH_URL, force=False)

    for page in PdfReader(out / "study.pdf").pages:
        assert round(float(page.mediabox.width) * 25.4 / 72) == 210
        assert round(float(page.mediabox.height) * 25.4 / 72) == 297


@pytest.mark.parametrize("req", ["PDF-05"])
def test_pdf_is_readable_and_includes_title(req, make_export_service, workdir):
    from pypdf import PdfReader

    out = rich_pack(workdir)

    result = make_export_service().run(WATCH_URL, force=False)

    assert result.ok
    data = (out / "study.pdf").read_bytes()
    assert data.startswith(b"%PDF")
    assert len(PdfReader(out / "study.pdf").pages) >= 1
    assert "Grafos: uma introdução" in flat(pdf_text(out / "study.pdf"))


@pytest.mark.parametrize("req", ["PDF-05"])
def test_unreadable_render_exits_failed_without_pdf(req, make_export_service, workdir, monkeypatch):
    from youtube_notes.export import service

    out = seed_recall_pack(workdir)
    monkeypatch.setattr(service, "render_pdf", lambda pack: b"")

    result = make_export_service().run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == "PDF export failed"
    assert not (out / "study.pdf").exists()


@pytest.mark.parametrize("req", ["PDF-05"])
def test_render_without_title_exits_failed_without_pdf(req, make_export_service, workdir, monkeypatch):
    from youtube_notes.export import pdf, service
    from youtube_notes.notes.models import StudyPack

    out = seed_recall_pack(workdir)
    real = pdf.render_pdf
    monkeypatch.setattr(
        service, "render_pdf", lambda pack: real(StudyPack.model_validate({**pack.model_dump(), "title": "Other"}))
    )

    result = make_export_service().run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == "PDF export failed"
    assert not (out / "study.pdf").exists()


@pytest.mark.parametrize("req", ["PDF-06"])
def test_pdf_includes_every_pack_field_as_stored(req, make_export_service, workdir):
    import json

    out = rich_pack(workdir)
    pack = json.loads((out / "study_pack.json").read_text())

    make_export_service().run(WATCH_URL, force=False)

    text = flat(pdf_text(out / "study.pdf"))
    expected = [pack["title"], pack["source_url"], pack["summary"], *pack["takeaways"]]
    for t in pack["topics"]:
        expected += [t["title"], t["explanation"], *t["key_concepts"], *t["examples"]]
        expected += [s[k] for s in t["subtopics"] for k in ("title", "explanation")]
        expected += [d[k] for d in t["definitions"] for k in ("term", "definition")]
    for c in pack["flashcards"]:
        expected += [c["prompt"], c["answer"]]
    for q in pack["quizzes"]:
        expected += [q["stem"], *q["choices"], q["choices"][q["correct_index"]], q["explanation"]]
    for value in expected:
        assert flat(value) in text, value


def pdf_links(path) -> list[str]:
    from pypdf import PdfReader

    links = []
    for page in PdfReader(path).pages:
        for annot in page.get("/Annots") or []:
            action = annot.get_object().get("/A")
            if action and "/URI" in action:
                links.append(action["/URI"])
    return links


def ordered(text: str, parts: list[str]) -> bool:
    at = 0
    for part in parts:
        at = text.find(part, at)
        if at < 0:
            return False
        at += len(part)
    return True


@pytest.mark.parametrize("req", ["PDF-07"])
def test_sections_in_order_with_topic_time_and_link(req, make_export_service, workdir):
    out = rich_pack(workdir)

    make_export_service().run(WATCH_URL, force=False)

    text = flat(pdf_text(out / "study.pdf"))
    assert ordered(text, [
        "Grafos: uma introdução", "Summary", "Key Takeaways",
        "Grafos e árvores 0:01", "Кратчайший путь 1:02:05",
        "Flashcards", "Quiz", "Answers",
    ])
    assert f"https://youtu.be/{VIDEO_ID}?t=1" in text
    assert f"https://youtu.be/{VIDEO_ID}?t=3725" in text
    links = pdf_links(out / "study.pdf")
    assert f"https://youtu.be/{VIDEO_ID}?t=1" in links
    assert f"https://youtu.be/{VIDEO_ID}?t=3725" in links


@pytest.mark.parametrize("req", ["PDF-08"])
def test_items_have_time_and_link_and_answers_come_last(req, make_export_service, workdir):
    out = rich_pack(workdir)

    make_export_service().run(WATCH_URL, force=False)

    text = flat(pdf_text(out / "study.pdf"))
    questions_at = text.index("Flashcards", text.index("Кратчайший путь 1:02:05"))
    answers_at = text.index("Answers", questions_at)
    questions, answers = text[questions_at:answers_at], text[answers_at:]
    assert "O que é um grafo? 0:01" in questions
    assert "Что такое путь? 1:02:05" in questions
    assert "Um grafo tem? 0:01" in questions
    assert "Путь это? 1:02:05" in questions
    assert questions.count(f"https://youtu.be/{VIDEO_ID}?t=1 ") == 2
    assert questions.count(f"https://youtu.be/{VIDEO_ID}?t=3725") == 2
    assert pdf_links(out / "study.pdf").count(f"https://youtu.be/{VIDEO_ID}?t=3725") == 3
    for hidden in ["Nós e arestas.", "Последовательность.", "Grafos ligam nós.", "Замкнутый путь.", " — "]:
        assert hidden not in questions
    assert ordered(answers, ["Nós e arestas.", "Последовательность."])
    assert "A. Nós — Grafos ligam nós." in answers
    assert "B. Цикл — Замкнутый путь." in answers


def assert_no_pdf(workdir):
    assert not list((workdir).rglob("*.pdf"))


@pytest.mark.parametrize("req", ["PDF-09"])
def test_missing_study_pack_fails_with_notes_hint(req, make_export_service, workdir):
    result = make_export_service().run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        f"No study notes found for video {VIDEO_ID}; run youtube-notes notes {WATCH_URL} first"
    )
    assert_no_pdf(workdir)
    assert not (workdir / "output").exists()


@pytest.mark.parametrize(
    "content",
    ["not json", '{"video_id": "x"}', None],
    ids=["not-json", "missing-fields", "zero-topics"],
)
@pytest.mark.parametrize("req", ["PDF-10"])
def test_invalid_study_pack_fails_with_force_hint(req, content, make_export_service, workdir):
    out = seed_recall_pack(workdir, topics=[])
    if content is not None:
        (out / "study_pack.json").write_text(content)

    result = make_export_service().run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        f"Study notes for video {VIDEO_ID} are invalid; run youtube-notes notes {WATCH_URL} --force"
    )
    assert_no_pdf(workdir)


@pytest.mark.parametrize("url", ["https://example.com/watch?v=dQw4w9WgXcQ", "not a url"])
@pytest.mark.parametrize("req", ["PDF-13"])
def test_invalid_url_fails(req, url, make_export_service, workdir):
    seed_recall_pack(workdir)

    result = make_export_service().run(url, force=False)

    assert not result.ok
    assert result.error_message == "Invalid YouTube video URL"
    assert_no_pdf(workdir)


@pytest.mark.parametrize(
    "lists", [{"flashcards": []}, {"quizzes": []}, {"flashcards": [], "quizzes": []}]
)
@pytest.mark.parametrize("req", ["PDF-15"])
def test_missing_recall_items_fails_with_recall_hint(req, lists, make_export_service, workdir):
    seed_recall_pack(workdir, **lists)

    result = make_export_service().run(WATCH_URL, force=False)

    assert not result.ok
    assert result.error_message == (
        f"No recall items found for video {VIDEO_ID}; run youtube-notes recall {WATCH_URL} first"
    )
    assert_no_pdf(workdir)


@pytest.mark.parametrize("req", ["PDF-15"])
def test_pack_without_recall_keys_fails_with_recall_hint(req, make_export_service, workdir):
    seed_pack(workdir)

    result = make_export_service().run(WATCH_URL, force=False)

    assert result.error_message.startswith(f"No recall items found for video {VIDEO_ID}")
    assert_no_pdf(workdir)


SOURCES = ["study_pack.json", "transcript.json", "metadata.json", "notes.md", "recall.md"]


def seed_sources(workdir, **lists):
    out = seed_recall_pack(workdir, **lists)
    (out / "recall.md").write_text("# Recall\n")
    return out, {name: (out / name).read_bytes() for name in SOURCES}


@pytest.mark.parametrize(
    "case", ["success", "force", "exists", "no_recall", "render_fails", "publish_fails"]
)
@pytest.mark.parametrize("req", ["PDF-11"])
def test_sources_unchanged_on_every_run(req, case, make_export_service, workdir, monkeypatch):
    from pathlib import Path

    from youtube_notes.export import service

    out, before = seed_sources(workdir, **({"quizzes": []} if case == "no_recall" else {}))
    if case in ("force", "exists"):
        (out / "study.pdf").write_bytes(b"%PDF old")
    if case == "render_fails":
        monkeypatch.setattr(service, "render_pdf", lambda pack: 1 / 0)
    if case == "publish_fails":
        monkeypatch.setattr(Path, "rename", lambda self, target: 1 / 0)

    make_export_service().run(WATCH_URL, force=case == "force")

    assert {name: (out / name).read_bytes() for name in SOURCES} == before


@pytest.mark.parametrize("req", ["PDF-16"])
def test_markdown_left_in_place_and_not_rewritten(req, make_export_service, workdir):
    import os

    out, before = seed_sources(workdir)
    for name in ("notes.md", "recall.md"):
        os.utime(out / name, (1_000_000, 1_000_000))

    result = make_export_service().run(WATCH_URL, force=False)

    assert result.ok
    for name in ("notes.md", "recall.md"):
        assert (out / name).read_bytes() == before[name]
        assert (out / name).stat().st_mtime == 1_000_000
    assert sorted(p.name for p in out.iterdir() if p.suffix == ".md") == ["notes.md", "recall.md"]


@pytest.mark.parametrize("missing", [["notes.md"], ["recall.md"], ["notes.md", "recall.md"]])
@pytest.mark.parametrize("req", ["PDF-22"])
def test_exports_when_markdown_missing(req, missing, make_export_service, workdir):
    out, _ = seed_sources(workdir)
    for name in missing:
        (out / name).unlink()

    result = make_export_service().run(WATCH_URL, force=False)

    assert result.ok
    assert (out / "study.pdf").is_file()
    for name in missing:
        assert not (out / name).exists()


def fail_placing_pdf(monkeypatch):
    from pathlib import Path

    real_rename = Path.rename

    def rename(self, target):
        if Path(target).name == "study.pdf" and ".export-tmp-" in str(self):
            raise OSError("disk full")
        return real_rename(self, target)

    monkeypatch.setattr(Path, "rename", rename)


@pytest.mark.parametrize("force", [False, True])
@pytest.mark.parametrize("req", ["PDF-14"])
def test_failed_publish_leaves_no_new_pdf(req, force, make_export_service, workdir, monkeypatch):
    out = seed_recall_pack(workdir)
    names_before = sorted(p.name for p in out.iterdir())
    fail_placing_pdf(monkeypatch)

    result = make_export_service().run(WATCH_URL, force=force)

    assert not result.ok
    assert result.error_message == "PDF export failed"
    assert sorted(p.name for p in out.iterdir()) == names_before


@pytest.mark.parametrize("req", ["PDF-14"])
def test_failed_forced_publish_keeps_previous_pdf(req, make_export_service, workdir, monkeypatch):
    out = seed_recall_pack(workdir)
    (out / "study.pdf").write_bytes(b"%PDF old")
    names_before = sorted(p.name for p in out.iterdir())
    fail_placing_pdf(monkeypatch)

    result = make_export_service().run(WATCH_URL, force=True)

    assert not result.ok
    assert (out / "study.pdf").read_bytes() == b"%PDF old"
    assert sorted(p.name for p in out.iterdir()) == names_before


@pytest.mark.parametrize("req", ["PDF-14"])
def test_pack_changed_during_render_publishes_nothing(req, make_export_service, workdir, monkeypatch):
    from youtube_notes.export import pdf, service

    out = seed_recall_pack(workdir)

    def render_then_change(pack):
        data = pdf.render_pdf(pack)
        (out / "study_pack.json").write_text((out / "study_pack.json").read_text() + " ")
        return data

    monkeypatch.setattr(service, "render_pdf", render_then_change)

    result = make_export_service().run(WATCH_URL, force=False)

    assert result.error_message == "PDF export failed"
    assert not (out / "study.pdf").exists()


@pytest.mark.parametrize("req", ["PDF-17"])
def test_existing_pdf_refused_without_force(req, make_export_service, workdir):
    out = seed_recall_pack(workdir)
    (out / "study.pdf").write_bytes(b"%PDF old")

    result = make_export_service().run(WATCH_URL, force=False)

    assert result.ok
    assert result.output_path == f"./output/{VIDEO_ID}/study.pdf"
    assert (out / "study.pdf").read_bytes() == b"%PDF old"


@pytest.mark.parametrize("req", ["PDF-18"])
def test_force_replaces_existing_pdf(req, make_export_service, workdir):
    out = seed_recall_pack(workdir)
    (out / "study.pdf").write_bytes(b"%PDF old")

    result = make_export_service().run(WATCH_URL, force=True)

    assert result.ok
    assert (out / "study.pdf").read_bytes() != b"%PDF old"
    assert "Intro to Graphs" in pdf_text(out / "study.pdf")
    assert not [p for p in out.iterdir() if p.name.startswith(".export-")]


@pytest.mark.parametrize(
    "title",
    ["量子力学 入門 講義", "ひらがな と カタカナ", "한국어 강의", "Intro to AI 🤖 lecture"],
)
@pytest.mark.parametrize("req", ["PDF-22"])
def test_valid_pack_in_any_script_exports(req, title, make_export_service, workdir):
    out = seed_recall_pack(workdir, title=title)

    result = make_export_service().run(WATCH_URL, force=False)

    assert result.ok, result.error_message
    assert flat(title) in flat(pdf_text(out / "study.pdf"))


@pytest.mark.parametrize("req", ["PDF-06"])
def test_cjk_and_emoji_fields_appear_as_stored(req, make_export_service, workdir):
    values = {
        "summary": "关于图的讲座 📚",
        "takeaways": ["グラフはつながりを表す", "그래프는 연결이다"],
    }
    topics = [topic("图论 ✨", 1.36, explanation="节点和边。", key_concepts=["隣接"], examples=["지하철 노선도"])]
    out = seed_recall_pack(
        workdir,
        topics=topics,
        flashcards=[card("什么是图？", 1.36, "节点和边 ✅")],
        quizzes=[quiz("グラフとは？", 1.36, choices=["点と線", "画像", "音"], explanation="正解です 🎉")],
        **values,
    )

    make_export_service().run(WATCH_URL, force=False)

    text = flat(pdf_text(out / "study.pdf"))
    for value in [
        values["summary"], *values["takeaways"], "图论 ✨", "节点和边。", "隣接", "지하철 노선도",
        "什么是图？", "节点和边 ✅", "グラフとは？", "点と線", "画像", "音", "正解です 🎉",
    ]:
        assert flat(value) in text, value


@pytest.mark.parametrize("req", ["REL-22"])
def test_export_reuses_existing_pdf_without_reading_the_pack(
    req, make_export_service, workdir
):
    out = seed_recall_pack(workdir)
    (out / "study.pdf").write_bytes(b"%PDF old")
    (out / "study_pack.json").write_text("not a pack")

    result = make_export_service().run(WATCH_URL, force=False)

    assert result.ok
    assert result.output_path == f"./output/{VIDEO_ID}/study.pdf"
    assert (out / "study.pdf").read_bytes() == b"%PDF old"


@pytest.mark.parametrize("req", ["REL-23"])
def test_export_force_rewrites_existing_pdf(req, make_export_service, workdir):
    out = seed_recall_pack(workdir)
    (out / "study.pdf").write_bytes(b"%PDF old")

    result = make_export_service().run(WATCH_URL, force=True)

    assert result.ok
    assert (out / "study.pdf").read_bytes() != b"%PDF old"
    assert "Intro to Graphs" in pdf_text(out / "study.pdf")
