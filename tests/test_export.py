import pytest

from conftest import VIDEO_ID, WATCH_URL, card, pdf_text, quiz, seed_recall_pack, topic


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
