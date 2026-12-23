# Reliability Design

**Spec**: `.specs/features/reliability/spec.md`
**Status**: Draft
**Reviewed**: review.md

---

## Architecture Overview

The files already written under the output root are the cache. Each command loads config, then either reuses a matching artifact or does the work it does today. `model` and `recall_model` on `study_pack.json` are the generation cache keys. `--refresh` and `--force` both skip the cache; on `ingest`, both still replace the whole video directory.

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant Config as load_app_config
    participant Svc as Ingest/Notes/Recall/Export
    participant Files as output_root/id
    participant Net as YouTube or LLM
    User->>CLI: command URL [--refresh] [--force] [--language]
    CLI->>Config: cwd toml, .env, environ
    alt invalid toml
        Config-->>CLI: Invalid config
        CLI-->>User: stderr, exit 1
    end
    CLI->>Svc: run(..., refresh or force)
    Svc->>Files: if video files exist, read cache under lock
    alt cache hit
        Svc-->>CLI: existing path, no YouTube or LLM
    else miss or refresh
        Svc->>Net: fetch or generate
        Svc->>Files: create output root if needed, publish with current restore-on-failure
    end
    CLI-->>User: stdout path or one stderr line
```

Every cache, config, retry, warning, and path rule runs in `src/youtube_notes/`, which the unit tests call. The CLI adds `--refresh`, loads config for the default factories, and maps results to exit code and output.

Config precedence is REL-26, REL-27, REL-28, REL-29. The API key is never read from toml (REL-28, REL-30).

---

## Code Reuse Analysis

### Existing Components to Leverage

| Component | Location | How to Use |
| --- | --- | --- |
| `parse_video_id`, stores, per-video lock | `src/youtube_notes/ingest/` | Cache reads and publishes stay on the current lock and temp/backup restore |
| `with_dotenv`, `load_settings` | `src/youtube_notes/notes/settings.py` | Extend model resolution: env/`.env` wins, else toml `model` |
| `YoutubeCaptionClient` timeout session | `src/youtube_notes/ingest/captions.py` | Map `ConnectionError`, retry timeout and connection up to 3 attempts |
| `StudyPack` | `src/youtube_notes/notes/models.py` | Add optional `model` and `recall_model`; old packs still validate and miss the cache |
| Notes/recall Markdown renderers | `src/youtube_notes/notes/markdown.py`, `src/youtube_notes/recall/markdown.py` | Cache hit rewrites a missing Markdown file from the saved pack |
| Result `warnings` lists | ingest, notes, recall services and CLI | Generated-caption warning uses the same stderr path |
| Fake caption, metadata, and LLM clients | `tests/fakes.py` | Cache-hit tests assert the fakes were not called |

### Integration Points

| System | Integration Method |
| --- | --- |
| `youtube-notes.toml` | `tomllib.load` from the current directory |
| `.env` and process environment | Existing `with_dotenv`; API key and base URL stay here |
| YouTube captions | Same adapter; retries wrap list and fetch |
| pytest | Register marker `live`; default addopts skip it unless `-m live` |

---

## Components

### App config

- **Purpose**: Load toml, resolve output root, language default, and model; reject a bad file before any command runs.
- **Location**: `src/youtube_notes/config.py`
- **Interfaces**:
  - `load_app_config(cwd: Path, environ: Mapping[str, str]) -> AppConfig`
  - `AppConfig.output_root: Path`, `output_label: str`, `language: str | None`, `model: str | None`, `api_key: str | None`
  - Raises `InvalidConfig` with message `Invalid config: youtube-notes.toml`
- **Dependencies**: `tomllib`, existing `with_dotenv`
- **Reuses**: NOTE-26 `.env` merge for the three model variables

`output_label` is `./output` when toml omits `output_dir`. Otherwise it is the toml string as written when that string is relative, or the absolute path when it is absolute. Services format every path that today hardcodes `./output` from this label (REL-40).

Empty toml strings count as unset. A missing file is REL-31.

### CLI

- **Purpose**: Add `--refresh` on all four commands; treat `--force` as refresh on notes, recall, and export; pass ingest `--force` through as today plus the same replace path as `--refresh`.
- **Location**: `src/youtube_notes/cli.py`
- **Interfaces**:
  - Each command gains `refresh: bool`
  - Default factories call `load_app_config` and build stores on `output_root`
  - `InvalidConfig` prints its message and exits 1
- **Dependencies**: App config, existing services
- **Reuses**: current result printing

`--language` on ingest still wins over toml `language`. The CLI passes the resolved requested language, or `None` when neither is set.

### Ingest service and caption client

- **Purpose**: Reuse a valid matching transcript; otherwise fetch, with retries on timeout and connection errors.
- **Location**: `src/youtube_notes/ingest/service.py`, `src/youtube_notes/ingest/captions.py`
- **Interfaces**:
  - `IngestService.run(url, language, refresh)`
  - `YoutubeCaptionClient.list_tracks` / `fetch_track` retry `CaptionTimeout` and new `CaptionConnection`
- **Dependencies**: CaptionClient, MetadataClient, TranscriptStore
- **Reuses**: `select_track`, current error map, directory replace on refresh

Order of operations:

1. Parse URL.
2. If the video directory does not exist, skip the cache read. A first ingest is a miss. Do not take the per-video lock until the directory exists or `write` creates the root.
3. If the video directory exists and not refresh: lock and load. A missing `transcript.json` or `metadata.json`, or a present file that fails REL-01's checks → REL-07. Valid pair, and requested language is absent or equals stored `language_code` → cache hit (REL-01 to REL-03). Requested language differs → miss (REL-04).
4. On a first-run miss: list and fetch with retries, then `store.write(..., force=False)` into a directory that does not yet exist.
5. On a REL-04 miss, refresh, or `--force`: list and fetch with retries, then `store.write(..., force=True)` so the existing directory is replaced and REL-06 warnings can fire.
6. On success, if `is_generated`, append the REL-32 warning.

`store.exists` no longer refuses a second ingest.

Retries live in the adapter so service tests can still fake the client. Adapter tests drive a fake API that raises `requests.Timeout` or `requests.ConnectionError`. No sleep between attempts. After 3 failures the service prints `Ingest failed` (REL-34). Blocked, age-restricted, missing, disabled, unavailable, and invalid URL stay one attempt (REL-35).

### Notes, recall, and export services

- **Purpose**: Reuse a matching pack, recall set, or PDF; regenerate or rewrite only on miss or refresh.
- **Location**: `src/youtube_notes/notes/service.py`, `src/youtube_notes/recall/service.py`, `src/youtube_notes/export/service.py`
- **Interfaces**:
  - `NotesService(llm_factory, store, model: str | None, api_key: str | None)` and the same two fields on `RecallService`
  - `run(url, refresh)`
  - Notes cache key: pack `model` equals the constructor `model` and pack `language_code` equals transcript `language_code`
  - Recall cache key: non-empty flashcards and quizzes, `recall_model` equals the constructor `model`
  - Export cache key: `study.pdf` exists
- **Dependencies**: existing stores, `llm_factory` only on a miss
- **Reuses**: current read, validate, generate, and publish paths

Default factories pass `AppConfig.model` and `AppConfig.api_key` into the constructors. Notes and recall exit with REL-26 when `model` is unset, including before a cache hit (REL-50). A cache comparison uses that `model` and never calls `llm_factory`. A cache hit skips the REL-45 API key check (REL-51). A miss checks REL-45 before `llm_factory`. A missing Markdown file on a hit is rendered from the saved pack and written under the lock.

Order on notes: REL-15 invalid pack, then REL-48 language mismatch, then REL-11 model miss, then REL-08 hit. Order on recall: REL-19 invalid pack, then REL-18 model miss or REL-49 partial recall, then REL-16 hit. A model miss or partial recall regenerates and publishes with replace, even without `--refresh`. Publish helpers take `replace: bool` instead of treating a present file as `OutputExists` when the service already decided to regenerate.

Invalid pack or transcript messages that today say `--force` say `--refresh` (REL-07, REL-15, REL-19). Export still uses PDF-10's `--force` wording for an invalid pack when it must read the pack; a PDF cache hit does not read the pack (REL-22).

### Live tests

- **Purpose**: One opt-in ingest against real YouTube.
- **Location**: `tests/test_live.py`, `pyproject.toml`
- **Interfaces**: `@pytest.mark.live`; skip unless `YOUTUBE_NOTES_LIVE=1`
- **Reuses**: production caption and oEmbed adapters

Default `uv run pytest tests` skips `live`. STATE.md Testing gains a live YouTube row when tasks are written.

---

## Data Models

`StudyPack` gains:

```python
model: str | None = None
recall_model: str | None = None
```

Notes writes `model` (REL-12). Recall writes `recall_model` and leaves `model` unchanged (REL-21). `None` means an old pack: cache miss, then regenerate. Export and Markdown ignore both fields.

`AppConfig` is a dataclass, not a Pydantic file model. Toml is input, not a stored artifact.

---

## Error Handling

Config is loaded before URL work that would call YouTube or the LLM. Invalid config writes nothing.

Ingest creates the output root before any lock, matching today's `write`. Cache-hit reads lock only when the video files already exist. Notes, recall, and export keep today's lock around their reads. A failed refresh uses the current temp/backup restore, so the previous directory or files stay (REL-41 to REL-43).

| Condition | Result |
| --- | --- |
| Invalid toml | REL-30 |
| Ingest cache invalid | REL-07 |
| Notes/recall pack invalid | REL-15, REL-19 |
| Caption timeout or connection after 3 attempts | REL-34 |
| Missing model after env and toml | REL-26, REL-50 |
| Missing API key on a miss | REL-45 |
| Partial ingest directory | REL-07 |

---

## Must never

| # | Mechanism |
| --- | --- |
| N1 | Notes compares pack `model` to the resolved current model; recall compares `recall_model`. A missing or different value is a miss and regenerates (REL-11, REL-18). |
| N2 | Each service returns on a cache hit before constructing a caption client call or `llm_factory` (REL-03, REL-09, REL-17). |
| N3 | `load_app_config` rejects `api_key` and any unknown key. The API key is read only through `with_dotenv` / the environment. `.env` stays gitignored (REL-28, REL-30). |
| N4 | Refresh uses the existing publish restore. A failed write puts the previous files back and the CLI exits 1 (REL-41 to REL-43). |
| N5 | Every successful ingest, including a cache hit, appends the generated-caption warning when `is_generated` is true (REL-32). |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| --- | --- | --- | --- |
| Paths and "already exists" errors hardcode `./output` | `src/youtube_notes/cli.py:23`, `src/youtube_notes/ingest/service.py:91`, `src/youtube_notes/notes/service.py:143` | A custom `output_dir` would print the wrong path | Format every user-facing path from `AppConfig.output_label` (REL-40) |
| `StudyPack` has no model fields | `src/youtube_notes/notes/models.py:66` | A model change would reuse the wrong notes | Optional `model` and `recall_model`; missing means miss |
| Second ingest refuses if the directory exists | `src/youtube_notes/ingest/service.py:93` | REL-01 cannot pass | Replace the refuse path with the cache-hit check |
| `requests.ConnectionError` is unmapped | `src/youtube_notes/ingest/captions.py:63` | Connection failures become a generic ingest error and are not retried | Map to `CaptionConnection` and retry with timeout |
| Notes publish refuses an existing pack unless `force` | `src/youtube_notes/notes/store.py:43` | A model-miss regenerate would fail | Pass replace when the service decided to regenerate |
| Existing tests expect refuse-on-rerun | `tests/test_cli.py:76`, `tests/test_notes.py:632` | The suite would fail after cache reuse | Update those tests in the slice that changes the command |
| Default factories ignore toml | `src/youtube_notes/cli.py:16` | Config would never apply | Factories load `AppConfig` |

---

## Tech Decisions

| Decision | Choice | Rationale |
| --- | --- | --- |
| Cache store | Existing output files | User chose approach A |
| Retry wait | No sleep | Spec sets attempt count, not delay; tests stay fast |
| Toml parser | stdlib `tomllib` | Python 3.12+; no new dependency |
| `model` / `recall_model` | Optional strings on `StudyPack` | Old packs still validate; absence is a miss |
| Live skip | pytest marker `live` plus `YOUTUBE_NOTES_LIVE=1` | Matches Q8 |

These choices stay in this feature. AD-001 still holds: config, captions, and the LLM remain behind the same boundaries.
