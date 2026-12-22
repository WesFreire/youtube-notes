# Study Notes Design

**Spec**: `.specs/features/study-notes/spec.md`
**Status**: Draft
**Reviewed**: review.md

---

## Architecture Overview

A new `notes` subcommand calls one `NotesService`. The service reads the files ingest saved, splits the transcript into chunks, asks the LLM for topics per chunk, then asks once more for the summary and takeaways from the merged topics. It validates every reply, assembles a `StudyPack`, renders Markdown from that model, and hands both to a `NotesStore` that publishes them under the same per-video lock ingest uses. The LLM sits behind a `LlmClient` protocol (AD-001); tests inject a fake.

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant Notes as NotesService
    participant Files as ./output/<id>/
    participant LLM as LlmClient
    participant Store as NotesStore
    User->>CLI: youtube-notes notes URL [--force]
    CLI->>Notes: run(url, force)
    Notes->>Notes: parse video id (NOTE-24)
    Notes->>Files: read transcript.json, metadata.json (NOTE-17, NOTE-18)
    Notes->>Files: refuse if study_pack.json exists and not force (NOTE-19)
    Notes->>Notes: build LlmClient from env (NOTE-15, NOTE-16)
    loop each chunk (NOTE-09)
        Notes->>LLM: topics for chunk
        LLM-->>Notes: JSON reply, validated; one retry (NOTE-12)
    end
    Notes->>LLM: summary and takeaways from merged topics
    Notes->>Notes: assemble StudyPack, render notes.md
    Notes->>Store: publish both files under lock (NOTE-20, NOTE-21)
    Notes-->>CLI: notes path or mapped error
    CLI-->>User: stdout path or one stderr line
```

Every rule - chunking, timestamp checks, ordering, retry, error mapping, Markdown layout - runs in `src/youtube_notes/notes/`, which the unit tests call directly. The CLI only forwards arguments and maps the result to exit code and output, as `ingest` does.

---

## Code Reuse Analysis

### Existing Components to Leverage

| Component | Location | How to Use |
| --- | --- | --- |
| `parse_video_id`, `InvalidVideoUrl` | `src/youtube_notes/ingest/urls.py` | Same URL rules as ING-01 for NOTE-01 and NOTE-24 |
| `load_transcript`, `load_metadata` | `src/youtube_notes/ingest/store.py` | Read and validate stored files; a `ValidationError` or JSON error maps to NOTE-18 |
| `TranscriptDocument`, `Snippet`, `MetadataDocument` | `src/youtube_notes/ingest/models.py` | Input types |
| Per-video lock `./output/.lock-<video_id>` | `src/youtube_notes/ingest/store.py` `TranscriptStore._lock` | Rename to public `lock(video_id)`; `NotesStore` takes the same lock so `notes` never races `ingest --force` on one video |
| `IngestResult` shape, `service_factory` pattern | `src/youtube_notes/ingest/service.py`, `src/youtube_notes/cli.py` | `NotesResult` and `notes_service_factory` mirror them so tests swap the service the same way |
| Fakes and `workdir` fixture | `tests/fakes.py`, `tests/conftest.py` | Add `FakeLlmClient`; reuse `workdir` |

### Integration Points

| System | Integration Method |
| --- | --- |
| OpenAI-compatible API | `openai` SDK `OpenAI(api_key, base_url).chat.completions.create(model, messages, timeout=300)` |
| Local disk | Read `./output/<video_id>/transcript.json` and `metadata.json`; write `study_pack.json` and `notes.md` in the same directory |

---

## Components

### CLI

- **Purpose**: Add `youtube-notes notes <url> [--force]`.
- **Location**: `src/youtube_notes/cli.py`
- **Interfaces**:
  - `notes(url: str, force: bool)` - calls `notes_service_factory().run(url, force)`; prints `output_path` on success, `error_message` to stderr and exit 1 otherwise
  - `notes_service_factory: Callable[[], NotesService]` - module attribute tests replace
- **Dependencies**: NotesService
- **Reuses**: the `ingest` command's result handling

### Settings

- **Purpose**: Read the LLM configuration from the environment.
- **Location**: `src/youtube_notes/notes/settings.py`
- **Interfaces**:
  - `load_settings(environ: Mapping[str, str]) -> LlmSettings` - raises `MissingSetting(message)` with the NOTE-15 or NOTE-16 text; checks `YOUTUBE_NOTES_MODEL` first, then `OPENAI_API_KEY`; an empty or whitespace-only value counts as unset
  - `with_dotenv(environ: Mapping[str, str], path: Path) -> dict[str, str]` (NOTE-26) - returns `environ` plus, for each of `YOUTUBE_NOTES_MODEL`, `OPENAI_API_KEY`, `OPENAI_BASE_URL` that is unset or whitespace-only in `environ`, the value from `path` when the file exists, parsed by `dotenv_values` from `python-dotenv`; the CLI calls it with `Path.cwd() / ".env"` before `load_settings`, and nothing is written to `os.environ`
  - `LlmSettings`: `model: str`, `api_key: str`, `base_url: str | None` (from `OPENAI_BASE_URL`, `None` when unset or empty)
- **Dependencies**: none
- **Reuses**: none

### LLM client

- **Purpose**: Send one chat request and return the reply text, hiding SDK types.
- **Location**: `src/youtube_notes/notes/llm.py`
- **Interfaces**:
  - `LlmReply`: `content: str`, `finish_reason: str`
  - `LlmClient.complete(messages: list[dict[str, str]]) -> LlmReply`
  - `OpenAICompatibleClient(settings: LlmSettings, client=None)` - builds `openai.OpenAI(api_key=..., base_url=...)` unless a client is injected; calls `chat.completions.create(model=settings.model, messages=messages, timeout=300)` and returns `choices[0].message.content or ""` and `choices[0].finish_reason`
- **Dependencies**: `openai` SDK
- **Reuses**: none

The adapter maps SDK errors to domain errors, checking subclasses first: `APITimeoutError` → `LlmTimeout`; `APIConnectionError` → `LlmUnreachable`; `AuthenticationError` → `LlmAuthRejected`; `RateLimitError` → `LlmRateLimited`; any other `openai.APIError` → `LlmFailed(detail)`, where `detail` is the `message` field of the exception's `body` (the SDK keeps the provider's error object there; a list body is unwrapped to its first item), else `body` when it is a non-empty string, else the exception's `message` attribute, which the service appends to NOTE-23's "returned an error" text. The SDK keeps its default two retries for connection errors, 429, and 5xx; the service never retries those itself. Tests use `FakeLlmClient`, which returns queued `LlmReply` values or raises queued errors and records every `messages` list it received.

### Chunker

- **Purpose**: Split snippets into consecutive chunks under a size limit.
- **Location**: `src/youtube_notes/notes/chunks.py`
- **Interfaces**:
  - `chunk_snippets(snippets: list[Snippet], limit: int = CHUNK_CHARS) -> list[list[Snippet]]`
  - `CHUNK_CHARS = 6000`
- **Dependencies**: none
- **Reuses**: `Snippet`

Size of a chunk is the sum of `len(snippet.text) + 1` over its snippets. Snippets are appended in order; a snippet that would push the current chunk past `limit` starts a new chunk. A single snippet longer than `limit` forms a chunk alone. A transcript at or under `limit` is one chunk. The concatenation of the chunks equals the input list (NOTE-09). The service accepts `chunk_limit` in its constructor so tests force several chunks with a small fixture.

### Prompts and reply parsing

- **Purpose**: Build the two request kinds and turn a reply into validated models.
- **Location**: `src/youtube_notes/notes/prompts.py`
- **Interfaces**:
  - `topics_messages(chunk: list[Snippet], language_code: str) -> list[dict]` - system message states the JSON shape of `ChunkNotes` and "Write every field in the language with code `<language_code>`" (NOTE-06); user message lists one line per snippet, `[<start>] <text>`, where `<start>` is `repr(snippet.start)`, and says each topic `start` must be copied from one of those bracketed values
  - `summary_messages(topics: list[Topic], language_code: str) -> list[dict]` - same language instruction; user message is the merged topics as JSON; asks for `PackSummary`
  - `retry_messages(previous: list[dict], reply: LlmReply, error: str) -> list[dict]` - appends the assistant reply and a user message "Your reply was invalid: <error>. Reply again with only the corrected JSON."
  - `parse_reply(reply: LlmReply, model: type[T]) -> T` - raises `InvalidReply(error)` when `finish_reason == "length"`, when the content is not JSON, or when the model fails validation; strips one surrounding Markdown code fence before `json.loads`
- **Dependencies**: Pydantic models
- **Reuses**: none

### Notes service

- **Purpose**: Run the use case in the order below.
- **Location**: `src/youtube_notes/notes/service.py`
- **Interfaces**:
  - `NotesService(llm_factory: Callable[[], LlmClient], store: NotesStore, chunk_limit: int = CHUNK_CHARS)`
  - `NotesService.run(url: str, force: bool) -> NotesResult`
  - `NotesResult`: `ok: bool`, `output_path: str | None`, `error_message: str | None`
- **Dependencies**: URL parser, loaders, Settings (through `llm_factory`), LlmClient, Chunker, Prompts, Renderer, NotesStore
- **Reuses**: `parse_video_id`, `load_transcript`, `load_metadata`

Order of operations - every check before any model request, every model request before any write:

1. Parse the video id (NOTE-24).
2. Holding `transcripts.lock(video_id)` only for the reads: if `transcript.json` is missing, NOTE-17. If either file fails to load, or the transcript has zero snippets, NOTE-18. Keep the raw bytes of `transcript.json` for step 9.
3. If `study_pack.json` exists and `force` is false, NOTE-19.
4. Call `llm_factory()`; `MissingSetting` returns its message (NOTE-15, NOTE-16).
5. For each chunk in order: request topics; parse as `ChunkNotes`; check every topic `start` is the `start` of a snippet in that chunk (this enforces NOTE-05 and NOTE-11). On `InvalidReply` or a failed start check, send one retry with the error; a second failure returns NOTE-13. Any `Llm*` error returns its NOTE-23 message.
6. Merge topics from all chunks and sort by `start`, stable (NOTE-07).
7. Request summary and takeaways; parse as `PackSummary`, with the same single retry and NOTE-13 on a second failure. The summary input is each topic's `title` and `explanation` only, serialized as JSON. When that input exceeds `SUMMARY_CHARS = 12000`, split the topics in order into batches whose input stays under the limit, request a `PackSummary` per batch, then summarize those partial summaries and takeaways the same way, repeating until one request fits. Every request in this step gets the same single retry.
8. Build `StudyPack` (NOTE-04), render `notes.md` (NOTE-08).
9. `store.publish(pack, markdown, force, transcript_bytes)`; `OutputExists` returns the NOTE-19 message; any other exception, `TranscriptChanged` and `StoreLocked` included, returns `Note generation failed`.
10. Return `output_path="./output/<video_id>/notes.md"` (NOTE-03).

### Ingest changes for NOTE-25

- **Purpose**: Tell the user when `ingest --force` removes study notes.
- **Location**: `src/youtube_notes/ingest/store.py`, `src/youtube_notes/ingest/service.py`, `src/youtube_notes/cli.py`
- **Interfaces**:
  - `TranscriptStore.write(...) -> WriteResult` with `path: Path` and `removed_notes: bool`; `removed_notes` is true when, under the lock, the directory being replaced held `study_pack.json` or `notes.md`
  - `IngestResult.warning: str | None` becomes `warnings: list[str]`; the CLI prints each on its own stderr line, the ING-25 metadata warning first, then the NOTE-25 warning
- **Dependencies**: none
- **Reuses**: the existing `--force` backup path, which already removes the old directory

### Markdown renderer

- **Purpose**: Render `notes.md` from a validated `StudyPack`.
- **Location**: `src/youtube_notes/notes/markdown.py`
- **Interfaces**:
  - `render_markdown(pack: StudyPack) -> str`
  - `format_time(start: float) -> str` - `int(start)` seconds as `m:ss` under 3600, `h:mm:ss` from 3600
- **Dependencies**: StudyPack
- **Reuses**: none

Layout, top to bottom (NOTE-08): `# <title>`; `<source_url>` as `[<source_url>](<source_url>)`; `## Summary` and the summary; `## Key Takeaways` and `- <takeaway>` per line; per topic `## <title> [<time>](https://youtu.be/<video_id>?t=<int(start)>)`, the explanation, `### <subtopic title>` and its explanation per subtopic, then `**Definitions**` with `- **<term>**: <definition>`, `**Key concepts**` with `- <concept>`, `**Examples**` with `- <example>`. A list block with no items is omitted. Blocks are separated by one blank line; the file ends with a newline. In a topic heading, `\`, `[`, and `]` in the title are escaped with a backslash so the timestamp link stays intact. Text placed on a single line - the title, topic and subtopic titles, each takeaway, term, definition, key concept, and example - has every whitespace run, newlines included, collapsed to one space; explanations and the summary keep their line breaks.

### Notes store

- **Purpose**: Publish `study_pack.json` and `notes.md` together, or neither.
- **Location**: `src/youtube_notes/notes/store.py`
- **Interfaces**:
  - `NotesStore(output_root: Path, transcripts: TranscriptStore)`
  - `NotesStore.pack_exists(video_id: str) -> bool`
  - `NotesStore.publish(pack: StudyPack, markdown: str, force: bool, transcript_bytes: bytes) -> Path`
- **Dependencies**: `TranscriptStore.lock`
- **Reuses**: the ingest store's lock, temp, backup, and restore pattern

Publish path, all inside `./output/<video_id>/` while holding `transcripts.lock(video_id)`:

1. If `transcript.json` no longer exists or its bytes differ from `transcript_bytes`, raise `TranscriptChanged`: an ingest replaced the transcript while the model ran, and the pack's starts were checked against the old snippets. If `study_pack.json` exists and `force` is false, raise `OutputExists`.
2. Create `.notes-tmp-<pid>/`, write `study_pack.json` and `notes.md` into it, and read `study_pack.json` back through `StudyPack`.
3. For each of the two names that already exists, rename it into `.notes-bak-<pid>/`.
4. Rename `study_pack.json`, then `notes.md`, from the temp directory into place.
5. Delete the temp and backup directories.

On any failure in steps 2-4: remove whichever new file was already renamed into place, move backed-up files back, delete the temp and backup directories, and re-raise (NOTE-21). The store opens no handle on `transcript.json` or `metadata.json` (NOTE-22).

---

## Data Models

```python
NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

class Subtopic(BaseModel):
    title: NonBlank
    explanation: NonBlank

class Definition(BaseModel):
    term: NonBlank
    definition: NonBlank

class Topic(BaseModel):
    title: NonBlank
    start: float = Field(ge=0)
    explanation: NonBlank
    subtopics: list[Subtopic]
    definitions: list[Definition]
    key_concepts: list[NonBlank]
    examples: list[NonBlank]

class ChunkNotes(BaseModel):          # one topics reply
    topics: list[Topic] = Field(min_length=1)

class PackSummary(BaseModel):         # the summary reply
    summary: NonBlank
    takeaways: list[NonBlank] = Field(min_length=1)

class StudyPack(BaseModel):           # study_pack.json
    video_id: str
    title: str
    source_url: str
    language_code: str
    summary: NonBlank
    takeaways: list[NonBlank] = Field(min_length=1)
    topics: list[Topic] = Field(min_length=1)
```

Location: `src/youtube_notes/notes/models.py`. `video_id`, `title`, `source_url` come from `MetadataDocument`; `language_code` from `TranscriptDocument`. Models ignore unknown keys in replies (Pydantic default), so extra fields from the model are dropped, not fatal.

---

## Error Handling

`NotesService.run` catches every exception after step 1 and returns a `NotesResult` with `ok=False`; the CLI never sees a traceback. Exceptions not named in the order of operations become `Note generation failed`. Because writes happen only in step 9, a failure in steps 1-8 writes nothing; the store's restore covers step 9.

---

## Must never

| # | Mechanism |
| --- | --- |
| N1 | `parse_reply` validates every reply through Pydantic and `finish_reason`; the service builds `StudyPack` only from parsed models, and `NotesStore.publish` re-reads `study_pack.json` through `StudyPack` before renaming. The CLI exits 0 only when `publish` returns (NOTE-12, NOTE-13). |
| N2 | Step 5 rejects any topic whose `start` is not the `start` of a snippet in its chunk, before the pack exists; the prompt gives the exact values to copy (NOTE-05). `publish` re-reads `transcript.json` under the lock and refuses when it changed since step 2, so starts are never published against a different transcript. |
| N3 | The service reads `transcript.json` and `metadata.json` through `load_transcript` and `load_metadata` only; `NotesStore` writes only `study_pack.json`, `notes.md`, and its own temp and backup directories (NOTE-22). |
| N4 | Step 5 loops over every chunk and returns an error on the first chunk that fails after its retry; there is no skip path. The per-chunk start check makes every chunk contribute a topic (NOTE-10, NOTE-11). |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| --- | --- | --- | --- |
| Ollama's default context window can be small and truncate long prompts without an error | Ollama server default | A chunk is partly ignored; topics still validate against the chunk | `CHUNK_CHARS = 6000` keeps a chunk near 1,500 tokens plus the prompt |
| `TranscriptStore._lock` is private and `NotesStore` needs it | `src/youtube_notes/ingest/store.py:37` | Coupling through a private name | Rename to `lock` and keep it a context manager; ingest tests keep passing |
| Models often wrap JSON in a Markdown fence | reply parsing | Valid notes rejected | `parse_reply` strips one surrounding fence |
| A local model on CPU can take minutes per chunk | `OpenAICompatibleClient` | A 300-second timeout ends the run | `LlmTimeout` maps to NOTE-23's timeout message; the limit is one constant |
| No live LLM in the default suite | tests | Adapter mapping is proven against SDK exception types only | Adapter tests raise real `openai` exception instances through an injected client |

---

## Tech Decisions

| Decision | Choice | Rationale |
| --- | --- | --- |
| LLM SDK | `openai` Python SDK | Reads `OPENAI_API_KEY`/`OPENAI_BASE_URL`, works with OpenAI, OpenRouter, and Ollama |
| Structured output | Prompted JSON plus Pydantic validation; no `response_format` | Not every OpenAI-compatible host supports JSON schema |
| Generation flow | Topics per chunk, then one summary request over merged topics | Keeps prompts small and timestamps tied to snippets |
| Request timeout | 300 seconds per request | Local models are slow; the SDK default is 10 minutes |
| Package | `src/youtube_notes/notes/` beside `ingest/` | Same ports-and-adapters layout (AD-001) |
