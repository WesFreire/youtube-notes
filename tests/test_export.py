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
