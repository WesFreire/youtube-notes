# STATE

## Decisions

### AD-001
- **Decision**: External I/O sits behind interfaces; production adapters call the real service, tests inject fakes.
- **Reason**: User chose ports and adapters for ingest: "Ports and adapters: CLI, ingest service, fakeable YouTube clients, Pydantic files (Recommended)"
- **Trade-off**: A few more types than a single script, in exchange for offline tests and later LLM fakes.
- **Scope**: CLI features that call YouTube, an LLM, or the filesystem as a boundary.
- **Date**: 2026-12-21
- **Status**: active

## Testing

> From the original project request (pytest, uv) - confirmed with the tasks approval.

| Code layer | Test type | Depth | Location | Command |
| --- | --- | --- | --- | --- |
| URL parser, track selection, ingest service, store | unit | 1:1 to criteria; every listed edge case | `tests/test_ingest.py` | `uv run pytest tests -vv` |
| Notes service, chunker, prompts, Markdown renderer, notes store | unit | 1:1 to criteria; every listed edge case | `tests/test_notes.py` | `uv run pytest tests -vv` |
| Recall service, batcher, prompts, Markdown renderer, recall store | unit | 1:1 to criteria; every listed edge case | `tests/test_recall.py` | `uv run pytest tests -vv` |
| Export service, PDF renderer, export store | unit | 1:1 to criteria; every listed edge case | `tests/test_export.py` | `uv run pytest tests -vv` |
| CLI | unit | happy, edge, and error paths through Typer | `tests/test_cli.py` | `uv run pytest tests -vv` |
| Caption, oEmbed, and LLM adapters | unit | map library, HTTP, and SDK results to domain types; fakes in service tests | `tests/test_adapters.py` | `uv run pytest tests -vv` |
| App config | unit | 1:1 to criteria; every listed edge case | `tests/test_config.py` | `uv run pytest tests -vv` |
| Live LLM | none in the default suite | opt-in only | - | - |
| Live YouTube | live | opt-in; skipped unless `YOUTUBE_NOTES_LIVE=1` and `-m live` | `tests/test_live.py` | `YOUTUBE_NOTES_LIVE=1 uv run pytest tests -m live -vv` |

Each test's verbose node id includes the requirement ID with a hyphen, for example `ING-01`.

## Handoff
