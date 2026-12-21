# Transcript Ingest Design

**Spec**: `.specs/features/transcript-ingest/spec.md`
**Status**: Draft
**Reviewed**: review.md

---

## Architecture Overview

The CLI parses arguments and calls one ingest service. The service owns URL parsing, language selection, error mapping, and the write order. Caption listing/fetch and oEmbed sit behind two protocols. A filesystem store writes Pydantic models to a temporary directory and renames it into place.

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant Ingest
    participant Captions
    participant OEmbed
    participant Store
    User->>CLI: youtube-notes ingest URL
    CLI->>Ingest: run(url, language, force)
    Ingest->>Ingest: parse video id (ING-01, ING-13, ING-24)
    Ingest->>Store: refuse if output exists and not force (ING-12)
    Ingest->>Captions: list tracks, then fetch chosen track
    Ingest->>OEmbed: fetch title and channel
    Ingest->>Store: write temp dir, validate, rename (ING-02, ING-20)
    Ingest-->>CLI: output path or mapped error
    CLI-->>User: stdout path or stderr message
```

Language selection runs in the ingest service, which tests call directly. The CLI only forwards flags and maps the service result to exit code, stdout, and stderr.

---

## Code Reuse Analysis

### Existing Components to Leverage

| Component | Location | How to Use |
| --- | --- | --- |
| None | empty repository | Create the package from scratch |

### Integration Points

| System | Integration Method |
| --- | --- |
| youtube-transcript-api 1.2.x | `YouTubeTranscriptApi().list(video_id)` then `Transcript.fetch()` |
| YouTube oEmbed | `GET https://www.youtube.com/oembed?url=<watch-url>&format=json` |
| Local disk | `./output/<video_id>/transcript.json` and `metadata.json` |

---

## Components

### CLI

- **Purpose**: Expose `youtube-notes ingest` and translate the service result into process I/O.
- **Location**: `src/youtube_notes/cli.py`
- **Interfaces**:
  - `main()` - Typer app entry point named `youtube-notes`
  - `ingest(url: str, language: str | None, force: bool)` - calls the service
  - On success the CLI prints exactly `./output/<video_id>` to stdout, using the parsed video id
- **Dependencies**: IngestService
- **Reuses**: none

### URL parser

- **Purpose**: Extract an 11-character video id from a supported watch URL, or reject the input.
- **Location**: `src/youtube_notes/ingest/urls.py`
- **Interfaces**:
  - `parse_video_id(url: str) -> str` - raises `InvalidVideoUrl` for unsupported, playlist-only, or bare-id input
- **Dependencies**: none
- **Reuses**: none

Accepted hosts: `youtube.com`, `www.youtube.com`, `m.youtube.com`, `youtu.be`. Accepted paths: `/watch?v=`, `/shorts/<id>`, `/embed/<id>`, `/live/<id>`, and `youtu.be/<id>`. Query parameters other than `v` are ignored. A URL whose path is `/playlist` or that has `list=` and no video id is rejected. An extracted id that is not exactly 11 characters from `[A-Za-z0-9_-]` raises `InvalidVideoUrl`.

### Caption client

- **Purpose**: List and fetch caption tracks without leaking library types into the service.
- **Location**: `src/youtube_notes/ingest/captions.py`
- **Interfaces**:
  - `CaptionTrack`: `language`, `language_code`, `is_generated`
  - `CaptionClient.list_tracks(video_id: str) -> list[CaptionTrack]`
  - `CaptionClient.fetch_track(video_id: str, language_code: str, is_generated: bool) -> FetchedCaptions`
- **Dependencies**: youtube-transcript-api in `YoutubeCaptionClient`
- **Reuses**: none

`YoutubeCaptionClient` maps library exceptions to `CaptionError` subclasses: `NoTranscript`, `TranscriptsDisabled`, `VideoUnavailable`, `AgeRestricted`, `RequestBlocked`. `IpBlocked` maps to the same `RequestBlocked` error as ING-15. List and fetch use a 30-second HTTP timeout; expiry maps to `CaptionTimeout`. Tests use `FakeCaptionClient`.

### Metadata client

- **Purpose**: Fetch title and channel, or report that metadata is unavailable.
- **Location**: `src/youtube_notes/ingest/metadata.py`
- **Interfaces**:
  - `VideoMetadata`: `title: str`, `channel: str`
  - `MetadataClient.fetch(video_id: str) -> VideoMetadata | None`
- **Dependencies**: stdlib `urllib.request` in `YoutubeOEmbedClient`
- **Reuses**: none

`fetch` returns `None` on any HTTP error, a 10-second timeout, or missing `title`/`author_name`. The service then applies ING-25. The oEmbed URL uses `https://www.youtube.com/watch?v=<video_id>`.

### Ingest service

- **Purpose**: Run the ingest use case in the order below.
- **Location**: `src/youtube_notes/ingest/service.py`
- **Interfaces**:
  - `IngestService.run(url: str, language: str | None, force: bool) -> IngestResult`
  - `IngestResult`: `ok`, `output_dir`, `warning`, `error_message`
- **Dependencies**: URL parser, CaptionClient, MetadataClient, TranscriptStore
- **Reuses**: none

Order of operations:

1. Parse the video id.
2. If `./output/<video_id>/` exists and `force` is false, return the ING-12 error. Do not call YouTube.
3. List tracks and choose one (see Data Models).
4. Fetch that track. Reject zero snippets (ING-19). Reject a fetched `video_id` that differs from the parsed id (ING-04).
5. Fetch metadata; `None` becomes the ING-25 warning path.
6. Ask the store to persist. On any failure after step 1, the store leaves no directory created by this run (ING-20).

### Transcript store

- **Purpose**: Validate and atomically publish the two JSON files.
- **Location**: `src/youtube_notes/ingest/store.py`
- **Interfaces**:
  - `TranscriptStore.exists(video_id: str) -> bool`
  - `TranscriptStore.write(transcript: TranscriptDocument, metadata: MetadataDocument, force: bool) -> Path`
- **Dependencies**: Pydantic models
- **Reuses**: none

Write path: create `./output` if needed, then acquire an exclusive lock on `./output/.lock-<video_id>` for the exists check through rename or restore. Create `./output/.tmp-<video_id>-<pid>/`, write both files, read them back through the Pydantic models, then rename onto `./output/<video_id>/`. `write(..., force=False)` refuses if the destination exists at publish time, leaves those files unchanged, and surfaces the ING-12 error. If `force` is true and the destination exists, rename the old directory to `./output/.bak-<video_id>-<pid>/`, rename the temp directory into place, then delete the backup. If any step fails, delete the temp directory and restore the backup when one exists. A second process that cannot take the lock returns an error; the CLI prints `Ingest failed` to stderr and exits 1.

---

## Data Models

### CaptionTrack / FetchedCaptions

```python
class CaptionTrack(BaseModel):
    language: str
    language_code: str
    is_generated: bool

class Snippet(BaseModel):
    text: str
    start: float
    duration: float

class FetchedCaptions(BaseModel):
    video_id: str
    language: str
    language_code: str
    is_generated: bool
    snippets: list[Snippet]
```

### TranscriptDocument

Same fields as `FetchedCaptions`. Written to `transcript.json`.

### VideoMetadata

```python
class VideoMetadata(BaseModel):
    title: str
    channel: str
```

Returned by `MetadataClient.fetch` on success.

### MetadataDocument

```python
class MetadataDocument(BaseModel):
    video_id: str
    source_url: str
    title: str
    channel: str
```

Written to `metadata.json`.

### Track selection

Input: listed tracks, optional `--language CODE`. Listing order is the order `CaptionClient.list_tracks` returns.

1. Choose the language code.
   - If `CODE` is set, the language code is `CODE`. If no listed track has that `language_code`, ING-23.
   - If `CODE` is unset and any track has `language_code` `en`, the language code is `en`.
   - If `CODE` is unset and no `en` track exists but some `language_code` starts with `en-`, the language code is the first such code in listing order.
   - If `CODE` is unset and no English track exists, the language code is the `language_code` of the first listed track (ING-06).
2. Keep only tracks with that language code.
3. Among the kept tracks, choose `is_generated=False` when one exists, otherwise the generated track (ING-11).
4. Fetch that exact `(language_code, is_generated)` pair.

---

## Error Handling

The service maps domain errors to the stderr strings in the spec. The CLI prints `error_message` to stderr and exits 1 when `ok` is false. Warnings print to stderr and still exit 0.

`CaptionTimeout`, store I/O failure, Pydantic read-back failure, lock failure, and any caption exception outside the mapped subclasses delete this run's temp directory, restore a `--force` backup when one exists, print `Ingest failed` to stderr, and exit 1.

Checks before any write: URL parse, existing output, track selection, non-empty snippets, matching video id.

---

## Must never

| # | Mechanism |
| --- | --- |
| N1 | The store names the directory from the parsed URL id. The service aborts if fetched `video_id` differs. Both JSON documents store that same id (ING-04). |
| N2 | The service returns an error for zero snippets before calling the store. The CLI exits 0 only when the store returns a path (ING-03, ING-19). |
| N3 | `Snippet` requires `start` and `duration`. The store re-reads written JSON through that model before rename (ING-05, ING-22). |
| N4 | Files are written under `./output/.tmp-<video_id>-<pid>/` and renamed only after validation. Failure deletes the temp directory and restores a `--force` backup (ING-20). |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| --- | --- | --- | --- |
| Empty repository, no test harness yet | project root | First slice must create `uv`, pytest, and the package layout | S1 creates the project skeleton with the happy path |
| youtube-transcript-api uses an undocumented YouTube endpoint | PyPI README Warning | Fetch can break without a code change | Map library errors to the spec messages; keep the client behind `CaptionClient` |
| Default pytest must not call YouTube | AD-001 | Flaky CI and blocked IPs | Service tests inject fakes; live calls stay unmarked and out of the default suite |
| `--force` replace can lose the old transcript if rename fails | store write path | Data loss, N4 | Backup rename, restore on failure |
| Two ingest processes can publish the same `video_id` at once | store write path | Lost or mixed transcript files | Exclusive lock per `video_id` from exists check through rename |
| Caption or oEmbed HTTP can hang | caption and metadata clients | CLI never returns | 30s caption timeout, 10s oEmbed timeout |

---

## Tech Decisions

| Decision | Choice | Rationale |
| --- | --- | --- |
| Architecture | Ports and adapters | User choice, recorded as AD-001 |
| Package layout | `src/youtube_notes/` with `uv` | Matches the original request |
| CLI library | Typer | Subcommand `ingest` with `--language` and `--force` |
| Models | Pydantic v2 | Original request; ING-22 validation |
| HTTP for oEmbed | stdlib `urllib.request` | One GET, no extra dependency |
| Tests | pytest, fakes for both clients | Original request; default suite stays offline |

---
