# Transcript Ingest Tasks

**Approved**: 2026-12-21 - user: "start the implementation"

**Slice gate**: `uv run pytest tests -q`
**Run all**: `uv run pytest tests -vv`
**Build**: `uv sync`; `uv run pytest`

## Slices

- [x] **S1** Parse a watch URL, fetch captions through fakes, write both JSON files, print the output path - ING-01, ING-02, ING-03, ING-04
  Where: `pyproject.toml`, `src/youtube_notes/`, `tests/test_cli.py`, `tests/test_ingest.py`
- [x] **S2** Persist snippet timestamps and reject invalid stored JSON - ING-05, ING-08, ING-22
- [x] **S3** Select language and prefer a manual track - ING-06, ING-07, ING-11, ING-23
- [x] **S4** Write metadata from oEmbed, including the metadata-failure warning path - ING-09, ING-10, ING-25
- [x] **S5** Reject bad URLs, playlists, and existing output unless `--force` - ING-12, ING-13, ING-21, ING-24
- [x] **S6** Fail closed on missing, empty, blocked, or unavailable captions - ING-14, ING-15, ING-16, ING-19
- [x] **S7** Fail closed on disabled or age-restricted captions, and publish atomically - ING-17, ING-18, ING-20

## Handoff

**Settled mid-build:** none
**Dispatched:** Verifier at afd9edc - returned (PASS)
**Walked:** none
