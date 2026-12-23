# Reliability Tasks

**Approved**: 2026-12-23 - user: "approved"
**Slice gate**: `uv run pytest tests -q`
**Run all**: `uv run pytest tests -vv`
**Run live**: `YOUTUBE_NOTES_LIVE=1 uv run pytest tests -m live -vv`
**Build**: `uv sync`; `uv run pytest`

## Slices

- [x] **S1** Ingest cache hit with default config: reuse a valid saved transcript, print the directory, and call no YouTube - REL-01, REL-02, REL-03, REL-31
  Where: `src/youtube_notes/config.py`, `src/youtube_notes/cli.py`, `src/youtube_notes/ingest/service.py`, `tests/test_ingest.py`, `tests/test_cli.py`, `tests/test_config.py`, `tests/conftest.py`
  Gate also runs: the whole suite, since ingest re-run and CLI factories change
- [x] **S2** Ingest language miss, `--refresh`/`--force` replace, and invalid or partial cache - REL-04, REL-05, REL-06, REL-07
  Where: `src/youtube_notes/ingest/service.py`, `src/youtube_notes/ingest/store.py`, `tests/test_ingest.py`, `tests/test_cli.py`
  Gate also runs: the whole suite
- [x] **S3** Notes cache hit, missing `notes.md` rewrite, and store `model` on success - REL-08, REL-09, REL-10, REL-12
  Where: `src/youtube_notes/notes/models.py`, `src/youtube_notes/notes/service.py`, `src/youtube_notes/notes/store.py`, `tests/test_notes.py`, `tests/conftest.py`
  Gate also runs: the whole suite, since `StudyPack` gains optional fields
- [x] **S4** Notes model miss, `--refresh`/`--force` regenerate, drop recall and PDF, invalid pack - REL-11, REL-13, REL-14, REL-15
  Where: `src/youtube_notes/notes/service.py`, `src/youtube_notes/notes/store.py`, `tests/test_notes.py`, `tests/test_cli.py`
  Gate also runs: the whole suite
- [x] **S5** Notes language mismatch regenerates; model is resolved before a hit; a hit skips the API key - REL-48, REL-50, REL-51
  Where: `src/youtube_notes/notes/service.py`, `src/youtube_notes/cli.py`, `tests/test_notes.py`
- [x] **S6** Recall cache hit, missing `recall.md` rewrite, and store `recall_model` - REL-16, REL-17, REL-21, REL-39
  Where: `src/youtube_notes/recall/service.py`, `src/youtube_notes/recall/store.py`, `tests/test_recall.py`, `tests/conftest.py`
  Gate also runs: the whole suite
- [x] **S7** Recall model miss, partial recall, `--refresh`/`--force`, invalid pack - REL-18, REL-19, REL-20, REL-49
  Where: `src/youtube_notes/recall/service.py`, `src/youtube_notes/recall/store.py`, `tests/test_recall.py`, `tests/test_cli.py`
  Gate also runs: the whole suite
- [x] **S8** Export cache hit, `--refresh`/`--force` rewrite, recall refresh drops the PDF - REL-22, REL-23, REL-24
  Where: `src/youtube_notes/export/service.py`, `src/youtube_notes/recall/service.py`, `src/youtube_notes/cli.py`, `tests/test_export.py`, `tests/test_recall.py`, `tests/test_cli.py`
  Gate also runs: the whole suite
- [x] **S9** Read `youtube-notes.toml` keys; env wins for model; `--language` wins; API key stays in env/`.env` - REL-25, REL-26, REL-27, REL-28
  Where: `src/youtube_notes/config.py`, `src/youtube_notes/notes/settings.py`, `src/youtube_notes/cli.py`, `tests/test_config.py`, `tests/test_cli.py`
- [x] **S10** `output_dir`, invalid toml, and paths that follow the configured root - REL-29, REL-30, REL-40
  Where: `src/youtube_notes/config.py`, `src/youtube_notes/cli.py`, services that print `./output`, `tests/test_config.py`, `tests/test_cli.py`
  Gate also runs: the whole suite
- [x] **S11** Auto-generated caption warning, ingest retries, retry exhaustion, no retry on permanent errors - REL-32, REL-33, REL-34, REL-35
  Where: `src/youtube_notes/ingest/captions.py`, `src/youtube_notes/ingest/service.py`, `src/youtube_notes/cli.py`, `tests/test_adapters.py`, `tests/test_ingest.py`
- [x] **S12** Failed refresh leaves previous files; LLM retries stay as they are - REL-41, REL-42, REL-43, REL-44
  Where: `src/youtube_notes/ingest/store.py`, `src/youtube_notes/notes/store.py`, `src/youtube_notes/recall/store.py`, `tests/test_ingest.py`, `tests/test_notes.py`, `tests/test_recall.py`
- [x] **S13** Missing API key on a miss; blocked and age-restricted ingest errors stay - REL-45, REL-46, REL-47
  Where: `src/youtube_notes/notes/service.py`, `src/youtube_notes/recall/service.py`, `src/youtube_notes/ingest/service.py`, `tests/test_notes.py`, `tests/test_recall.py`, `tests/test_ingest.py`
- [x] **S14** Default pytest skips `live`; opt-in live ingest; default suite keeps fake LLM - REL-36, REL-37, REL-38
  Where: `pyproject.toml`, `tests/test_live.py`, `tests/conftest.py`
  Gate also runs: `uv run pytest tests -q` still skips `live`

## Checks

**C1** - Human review of one real lecture confirms the notes are usable for study (roadmap Phase 5 acceptance)
Proof: walk `output/WRlfwBof66s` after the last slice, or another lecture the user names

## Handoff

**Settled mid-build:** none
**Dispatched:** Verifier at 1273428dea3d7e8e3ec5b80718c1e502691d97c6 returned
**Walked:** C1 walked `output/WRlfwBof66s`: `notes.md` has the lecture title, a Portuguese summary, five takeaways, and six timestamped topic sections with definitions, key concepts, and examples a student can study from.
