# Recall Tasks

**Approved**: 2026-12-22 - user: "approved, start implementation"

**Slice gate**: `uv run pytest tests -q`
**Run all**: `uv run pytest tests -vv`
**Build**: `uv sync`; `uv run pytest`

## Slices

- [x] **S1** Read the saved study pack, get flashcards and quizzes from a fake model, write them onto the pack and `recall.md`, print the Markdown path - RECALL-01, RECALL-02, RECALL-03, RECALL-04
  Where: `src/youtube_notes/notes/models.py` (add `flashcards` and `quizzes`), `src/youtube_notes/recall/`, `src/youtube_notes/cli.py`, `tests/test_recall.py`, `tests/test_cli.py`, `tests/test_notes.py` (pack keys gain the two empty lists)
- [x] **S2** Flashcard and quiz schema, starts from topic starts, and ascending order - RECALL-05, RECALL-06, RECALL-07, RECALL-11
- [x] **S3** Pack language, at least one card and one quiz per topic, and the full Markdown layout - RECALL-08, RECALL-09, RECALL-10
- [x] **S4** Retry an invalid reply once with the error, then fail with nothing written - RECALL-12, RECALL-13
- [x] **S5** Batch long packs, require every topic to contribute, and fail the run on a failed batch - RECALL-27, RECALL-28
- [x] **S6** Environment settings, missing model or key, and `.env` - RECALL-20, RECALL-21, RECALL-23, RECALL-26
  Where: `src/youtube_notes/cli.py` (reuse `_default_llm`), `tests/test_cli.py`
- [x] **S7** Provider error messages - RECALL-25
- [x] **S8** Missing or invalid study notes, bad URLs, and ingest files plus `notes.md` left untouched - RECALL-14, RECALL-15, RECALL-19, RECALL-24
- [x] **S9** Refuse existing recall unless `--force`, replace with `--force`, and publish both files or neither - RECALL-16, RECALL-17, RECALL-18
- [x] **S10** `notes --force` drops recall items, removes `recall.md`, and warns - RECALL-22
  Where: `src/youtube_notes/notes/store.py`, `src/youtube_notes/notes/service.py`, `src/youtube_notes/cli.py`, `tests/test_notes.py`
  Gate also runs: the whole suite, since notes publish and `NotesResult` change
- [x] **S11** `ingest --force` removes recall files with the old directory and keeps the current notes warning - RECALL-29
  Where: `tests/test_ingest.py`
  Gate also runs: the whole suite

## Handoff

**Settled mid-build:** ingest --force now counts a lone recall.md as notes for the NOTE-25 warning (S11)
**Dispatched:** Verifier at 2a208af, returned PASS
**Walked:** none
