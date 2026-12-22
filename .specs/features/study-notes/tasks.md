# Study Notes Tasks

**Approved**: 2026-12-21 - user: "approved, start implementation"

**Slice gate**: `uv run pytest tests -q`
**Run all**: `uv run pytest tests -vv`
**Build**: `uv sync`; `uv run pytest`

## Slices

- [x] **S1** Read the saved transcript, get topics and a summary from a fake model, write `study_pack.json` and `notes.md`, print the notes path - NOTE-01, NOTE-02, NOTE-03, NOTE-04
  Where: `src/youtube_notes/notes/` (models, prompts, service, markdown, store), `src/youtube_notes/cli.py`, `tests/fakes.py`, `tests/test_notes.py`, `tests/test_cli.py`
- [x] **S2** Topic timestamps from real snippets, ascending order, transcript language, and the full Markdown layout - NOTE-05, NOTE-06, NOTE-07, NOTE-08
- [x] **S3** Chunk long transcripts, require every chunk to contribute, fail the run on a failed chunk, and summarize in stages - NOTE-09, NOTE-10, NOTE-11
- [x] **S4** Retry an invalid reply once with the error, then fail with nothing written - NOTE-12, NOTE-13
- [x] **S5** Environment settings and the OpenAI-compatible adapter with provider error messages - NOTE-14, NOTE-15, NOTE-16, NOTE-23
  Where: `pyproject.toml` (add `openai`), `src/youtube_notes/notes/settings.py`, `src/youtube_notes/notes/llm.py`, `tests/test_adapters.py`
- [x] **S6** Missing or invalid stored files, bad URLs, and ingest files left untouched - NOTE-17, NOTE-18, NOTE-22, NOTE-24
- [x] **S7** Refuse an existing pack unless `--force`, replace with `--force`, and publish both files or neither - NOTE-19, NOTE-20, NOTE-21
  Where: `src/youtube_notes/ingest/store.py` (`_lock` becomes `lock`), `src/youtube_notes/notes/store.py`
- [x] **S8** `ingest --force` removes existing notes and warns - NOTE-25
  Where: `src/youtube_notes/ingest/store.py`, `src/youtube_notes/ingest/service.py`, `src/youtube_notes/cli.py`
  Gate also runs: the whole suite, since ingest's result type changes
- [x] **S9** Read the model variables from `./.env` when the shell leaves them unset or empty - NOTE-26
  Where: `pyproject.toml` (add `python-dotenv`), `src/youtube_notes/notes/settings.py`, `src/youtube_notes/cli.py`, `tests/test_notes.py`, `tests/test_cli.py`
- [x] **S10** Put the user's URL in the missing-transcript and invalid-files messages - NOTE-17, NOTE-18
- [ ] **S11** Report the provider's own error message, not the SDK's `Error code` text - NOTE-23
- [ ] **S12** Escape backslashes and brackets in topic headings - NOTE-08

## Handoff

**Settled mid-build:** none
**Dispatched:** Verifier at 07ad866 (round 1) - returned
**Walked:** none
