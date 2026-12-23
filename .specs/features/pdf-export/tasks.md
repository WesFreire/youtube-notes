# PDF Export Tasks

**Approved**: 2026-12-23 - user: "approved. start implementation"

**Slice gate**: `uv run pytest tests -q`
**Run all**: `uv run pytest tests -vv`
**Build**: `uv sync`; `uv run pytest`

## Slices

- [x] **S1** Read the saved study pack, render a PDF, write `study.pdf`, print the PDF path, and make no model request - PDF-01, PDF-02, PDF-03, PDF-12
  Where: `pyproject.toml` (add `fpdf2` and `pypdf`), `src/youtube_notes/export/`, `src/youtube_notes/cli.py`, `tests/test_export.py`, `tests/test_cli.py`, `tests/conftest.py`
- [x] **S2** A4 page, readable PDF, and pack text as stored - PDF-04, PDF-05, PDF-06
- [x] **S3** Section order, timestamp links, and answers after the questions - PDF-07, PDF-08
- [x] **S4** Missing or invalid study notes, missing recall items, and bad URLs - PDF-09, PDF-10, PDF-13, PDF-15
- [x] **S5** Leave the pack and Markdown untouched, and export when Markdown files are missing - PDF-11, PDF-16, PDF-22
- [x] **S6** Refuse an existing PDF unless `--force`, replace with `--force`, and publish the PDF or leave the previous file - PDF-14, PDF-17, PDF-18
- [x] **S7** `notes --force` removes `study.pdf` and warns - PDF-19
  Where: `src/youtube_notes/notes/store.py`, `src/youtube_notes/notes/service.py`, `tests/test_notes.py`
  Gate also runs: the whole suite, since notes publish changes
- [x] **S8** `recall --force` removes `study.pdf` and warns - PDF-20
  Where: `src/youtube_notes/recall/store.py`, `src/youtube_notes/recall/service.py`, `src/youtube_notes/cli.py`, `tests/test_recall.py`, `tests/test_cli.py`
  Gate also runs: the whole suite, since recall publish and `RecallResult` change
- [x] **S9** `ingest --force` removes `study.pdf` with the old directory and keeps the current notes warning - PDF-21
  Where: `src/youtube_notes/ingest/store.py`, `tests/test_ingest.py`
  Gate also runs: the whole suite

## Handoff

**Settled mid-build:** none
**Dispatched:** Verifier at `821f8fa` - returned (FAIL, 1 finding, closed in 142b126)
**Walked:** none
