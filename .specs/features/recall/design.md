# Recall Design

**Spec**: `.specs/features/recall/spec.md`
**Status**: Draft
**Reviewed**: review.md

---

## Architecture Overview

A new `recall` subcommand calls one `RecallService`. The service reads the `study_pack.json` that `notes` saved, splits the topics into batches under a size limit, and asks the LLM for flashcards and quizzes for each batch. It validates every reply, checks starts and per-topic coverage, merges the items, sorts them, writes them onto the pack, renders `recall.md`, and hands both to a `RecallStore` that publishes them under the same per-video lock ingest and notes use. The LLM stays behind the existing `LlmClient` protocol (AD-001); tests inject `FakeLlmClient`.

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant Recall as RecallService
    participant Files as ./output/<id>/
    participant LLM as LlmClient
    participant Store as RecallStore
    User->>CLI: youtube-notes recall URL [--force]
    CLI->>Recall: run(url, force)
    Recall->>Recall: parse video id (RECALL-24)
    Recall->>Files: read study_pack.json (RECALL-14, RECALL-15)
    Recall->>Files: refuse if recall exists and not force (RECALL-16)
    Recall->>Recall: build LlmClient from env (RECALL-21, RECALL-23, RECALL-26)
    loop each topic batch (RECALL-27)
        Recall->>LLM: flashcards and quizzes for batch
        LLM-->>Recall: JSON reply, validated; one retry (RECALL-12)
    end
    Recall->>Recall: merge, sort, assemble pack, render recall.md
    Recall->>Store: publish pack and recall.md under lock (RECALL-17, RECALL-18)
    Recall-->>CLI: recall.md path or mapped error
    CLI-->>User: stdout path or one stderr line
```

Every rule - batching, schema checks, timestamp checks, coverage, ordering, retry, error mapping, Markdown layout - runs in `src/youtube_notes/recall/`, which the unit tests call directly. The CLI only forwards arguments and maps the result to exit code and output, as `notes` does.

`notes --force` and `ingest --force` keep their current commands. Notes gains a warning and drops recall files (RECALL-22). Ingest already replaces the whole directory; its warning stays as the user chose (RECALL-29).

---

## Code Reuse Analysis

### Existing Components to Leverage

| Component | Location | How to Use |
| --- | --- | --- |
| `parse_video_id`, `InvalidVideoUrl` | `src/youtube_notes/ingest/urls.py` | Same URL rules as ING-01 for RECALL-01 and RECALL-24 |
| `TranscriptStore.lock` | `src/youtube_notes/ingest/store.py` | Same per-video lock as notes and ingest |
| `StudyPack`, `Topic`, `NonBlank` | `src/youtube_notes/notes/models.py` | Add `flashcards` and `quizzes` with default `[]` so packs written before this feature still load |
| `LlmClient`, `LlmReply`, `LlmError` subclasses | `src/youtube_notes/notes/llm.py` | Same adapter and error mapping (RECALL-20, RECALL-25) |
| `load_settings`, `with_dotenv`, `MissingSetting` | `src/youtube_notes/notes/settings.py` | Same env and `./.env` rules (RECALL-21, RECALL-23, RECALL-26) |
| `parse_reply`, `retry_messages`, `InvalidReply` | `src/youtube_notes/notes/prompts.py` | Same JSON parse, fence strip, `finish_reason` `length` check, and one retry |
| `format_time` | `src/youtube_notes/notes/markdown.py` | Same `m:ss` / `h:mm:ss` rule (RECALL-10) |
| `NotesResult` / `notes_service_factory` pattern | `src/youtube_notes/notes/service.py`, `src/youtube_notes/cli.py` | `RecallResult` and `recall_service_factory` so tests swap the service the same way |
| `FakeLlmClient` and `workdir` | `tests/fakes.py`, `tests/conftest.py` | Queue replies; seed a fixture pack |
| Notes publish temp/backup/restore | `src/youtube_notes/notes/store.py` | Same atomic pair write for `study_pack.json` and `recall.md` |

### Integration Points

| System | Integration Method |
| --- | --- |
| OpenAI-compatible API | Existing `OpenAICompatibleClient`; no new SDK calls |
| Local disk | Read `./output/<video_id>/study_pack.json`; write `study_pack.json` and `recall.md` in the same directory |

---

## Components

### CLI

- **Purpose**: Add `youtube-notes recall <url> [--force]`, and print the notes warning when `--force` drops recall items.
- **Location**: `src/youtube_notes/cli.py`
- **Interfaces**:
  - `recall(url: str, force: bool)` - calls `recall_service_factory().run(url, force)`; prints `output_path` on success, `error_message` to stderr and exit 1 otherwise
  - `recall_service_factory: Callable[[], RecallService]` - module attribute tests replace
  - `notes(...)` - after a successful run, print each `NotesResult.warnings` line to stderr, then the notes path
- **Dependencies**: RecallService, NotesService
- **Reuses**: the `notes` command's result handling; `_default_llm` for the production client

### Recall models

- **Purpose**: Hold flashcards, quiz items, and the batch reply shape.
- **Location**: `src/youtube_notes/notes/models.py` (same `StudyPack` the notes command writes)
- **Interfaces**: see Data Models
- **Dependencies**: Pydantic
- **Reuses**: `NonBlank`

`StudyPack` gains `flashcards: list[Flashcard] = []` and `quizzes: list[QuizItem] = []`. Notes keeps constructing a pack without those fields, so a new notes run writes empty lists (RECALL-22). A pack saved before this feature, with the fields absent, still validates (RECALL-01, RECALL-15).

### Batcher

- **Purpose**: Split topics into consecutive batches under a size limit.
- **Location**: `src/youtube_notes/recall/batches.py`
- **Interfaces**:
  - `batch_topics(topics: list[Topic], limit: int = RECALL_CHARS) -> list[list[Topic]]`
  - `RECALL_CHARS = 12000`
- **Dependencies**: `Topic`
- **Reuses**: the split rule from notes `chunk_snippets` (`if current and size + cost > limit`); the cost is `len(json.dumps(topic.model_dump(), ensure_ascii=False)) + 2`, the same JSON size notes `batch_items` uses. It does not copy `batch_items`'s `len(current) >= 2` guard, which would keep an oversized first topic in the batch with the next one.

Size of a topic is `len(json.dumps(topic.model_dump(), ensure_ascii=False)) + 2`. Topics stay in pack order. A topic that would push the current batch past `limit` starts a new batch. A single topic longer than `limit` forms a batch alone. A pack at or under `limit` is one batch. The concatenation of the batches equals the input list (RECALL-27). The service accepts `batch_limit` so tests force several batches with a small fixture.

### Prompts and reply checks

- **Purpose**: Build the recall request and reject a reply that breaks start or coverage rules.
- **Location**: `src/youtube_notes/recall/prompts.py`
- **Interfaces**:
  - `recall_messages(topics: list[Topic], language_code: str) -> list[dict]` - system message states the JSON shape of `RecallBatch` and "Write every field in the language with code `<language_code>`" (RECALL-08); user message is the batch topics as JSON (`title`, `start`, `explanation`, `subtopics`, `definitions`, `key_concepts`, `examples`) and says each item `start` must be copied from one of those topic `start` values, and that every topic in the batch must receive at least one flashcard and one quiz item
  - `check_batch(batch: RecallBatch, topics: list[Topic]) -> None` - raises `InvalidReply` when any item `start` is not a topic `start` in this batch (RECALL-07), or when any topic in this batch has no flashcard or no quiz item with that `start` (RECALL-09)
- **Dependencies**: Pydantic models, `parse_reply`
- **Reuses**: `parse_reply`, `retry_messages`

Quiz uniqueness and `correct_index` range live on `QuizItem` (RECALL-06), so a bad item fails `parse_reply` before `check_batch`. Duplicate choices are compared after the same strip `NonBlank` already applies.

### Recall service

- **Purpose**: Run the use case in the order below.
- **Location**: `src/youtube_notes/recall/service.py`
- **Interfaces**:
  - `RecallService(llm_factory: Callable[[], LlmClient], store: RecallStore, batch_limit: int = RECALL_CHARS)`
  - `RecallService.run(url: str, force: bool) -> RecallResult`
  - `RecallResult`: `ok: bool`, `output_path: str | None`, `error_message: str | None`
- **Dependencies**: URL parser, LlmClient, Batcher, Prompts, Renderer, RecallStore
- **Reuses**: `parse_video_id`, `load_settings` through `llm_factory`

Order of operations - every check before any model request, every model request before any write:

1. Parse the video id (RECALL-24).
2. If `./output/<video_id>/study_pack.json` is not a file, RECALL-14, with no lock: `TranscriptStore.lock` opens `./output/.lock-<video_id>` for write and raises `FileNotFoundError` when `./output` does not exist. When the file is present, hold `transcripts.lock(video_id)` only for the read: if the file is gone, RECALL-14. If it fails `StudyPack` validation or `topics` is empty, RECALL-15. Keep the raw bytes of `study_pack.json` for step 8. Keep the notes fields (`video_id`, `title`, `source_url`, `language_code`, `summary`, `takeaways`, `topics`) for RECALL-04.
3. If recall already exists and `force` is false, RECALL-16. Exists means `flashcards` or `quizzes` is non-empty, or `recall.md` is a file.
4. Call `llm_factory()`; `MissingSetting` returns its message (RECALL-21, RECALL-23).
5. For each batch in order: request recall items; parse as `RecallBatch`; run `check_batch`. On `InvalidReply`, send one retry with the error; a second failure returns RECALL-13. Any `Llm*` error returns its RECALL-25 message. A failed batch returns RECALL-28 and writes nothing.
6. Merge flashcards and quizzes from all batches and sort each list by `start`, stable (RECALL-11). Re-run the coverage check on the full topic list (RECALL-09).
7. Build the updated `StudyPack` from the notes fields kept in step 2 plus the merged lists (RECALL-04), render `recall.md` (RECALL-10).
8. `store.publish(pack, markdown, force, pack_bytes)`; `OutputExists` returns the RECALL-16 message; any other exception, `PackChanged` and `StoreLocked` included, returns `Recall generation failed`.
9. Return `output_path="./output/<video_id>/recall.md"` (RECALL-03).

### Recall store

- **Purpose**: Publish the updated `study_pack.json` and `recall.md` together, or neither.
- **Location**: `src/youtube_notes/recall/store.py`
- **Interfaces**:
  - `RecallStore(output_root: Path, transcripts: TranscriptStore)`
  - `RecallStore.recall_exists(video_id: str) -> bool` - true when `recall.md` exists, or `study_pack.json` loads and has a non-empty `flashcards` or `quizzes` list
  - `RecallStore.load_pack(video_id: str) -> tuple[StudyPack, bytes]` - raises `FileNotFoundError` or a validation/JSON error
  - `RecallStore.publish(pack: StudyPack, markdown: str, force: bool, pack_bytes: bytes) -> Path`
- **Dependencies**: `TranscriptStore.lock`
- **Reuses**: the notes store's lock, temp, backup, and restore pattern

Publish path, all inside `./output/<video_id>/` while holding `transcripts.lock(video_id)`:

1. If `study_pack.json` no longer exists or its bytes differ from `pack_bytes`, raise `PackChanged`: notes or ingest replaced the pack while the model ran, and the starts were checked against the old topics. If recall exists and `force` is false, raise `OutputExists`.
2. Create `.recall-tmp-<pid>/`, write `study_pack.json` and `recall.md` into it, and read `study_pack.json` back through `StudyPack`.
3. For each of `study_pack.json` and `recall.md` that already exists, rename it into `.recall-bak-<pid>/`.
4. Rename `study_pack.json`, then `recall.md`, from the temp directory into place.
5. Delete the temp and backup directories.

On any failure in steps 2-4: remove whichever new file was already renamed into place, move backed-up files back, delete the temp and backup directories, and re-raise (RECALL-18). The store opens no handle on `transcript.json`, `metadata.json`, or `notes.md` (RECALL-19).

### Markdown renderer

- **Purpose**: Render `recall.md` from a validated `StudyPack` that already holds recall items.
- **Location**: `src/youtube_notes/recall/markdown.py`
- **Interfaces**:
  - `render_recall(pack: StudyPack) -> str`
- **Dependencies**: StudyPack, `format_time`
- **Reuses**: `format_time` from `notes.markdown`

Layout, top to bottom (RECALL-10): `# <title>`; `<source_url>` as `[<source_url>](<source_url>)`; `## Flashcards`; then for flashcard `i` (1-based) a line `<i>. <prompt> [<time>](https://youtu.be/<video_id>?t=<int(start)>)`; `## Quiz`; then for quiz item `i` a line `<i>. <stem> [<time>](...)` followed by `- A. <choice>` and so on; `## Answers`; `### Flashcards` and `<i>. <answer>` per card; `### Quiz` and `<i>. <letter>. <correct choice> — <explanation>` per item. Blocks are separated by one blank line; the file ends with a newline. Flashcards and Quiz sections contain no answers, correct letters, or explanations. Single-line text - the title, each prompt, stem, choice, answer, and explanation - has every whitespace run collapsed to one space. In a prompt or stem, `\`, `[`, and `]` are escaped with a backslash so the timestamp link stays intact. Choice letters run `A`, `B`, `C`, … from index 0.

### Notes changes for RECALL-22

- **Purpose**: Drop recall items when notes are regenerated, and tell the user.
- **Location**: `src/youtube_notes/notes/store.py`, `src/youtube_notes/notes/service.py`, `src/youtube_notes/cli.py`
- **Interfaces**:
  - `NotesStore.publish` - `recall.md` joins the same locked publish as the notes pair. If it exists, rename it into `.notes-bak-<pid>/` with `study_pack.json` and `notes.md`. After the new pair is in place, leave `recall.md` unrestored so it is gone. If publish fails, restore `recall.md` with the previous pair. The new pack is built with empty `flashcards` and `quizzes` (StudyPack defaults).
  - `NotesResult.warnings: list[str]` - when, before publish, the pack had a non-empty recall list or `recall.md` existed, append `Warning: removed recall items for <video_id>; run youtube-notes recall <url> to regenerate`
- **Dependencies**: none
- **Reuses**: the existing notes `--force` replace path

A notes run without `--force` still refuses on existing `study_pack.json` (NOTE-19) and never reaches this path. A first notes run has no recall items, so it writes empty lists and prints no recall warning.

### Ingest and RECALL-29

`TranscriptStore.write(..., force=True)` already renames the whole `./output/<video_id>/` directory away, which removes `recall.md` and the pack. `removed_notes` stays true when `study_pack.json` or `notes.md` existed. The warning text stays the NOTE-25 string, as Q18 chose. No ingest code change is required for the warning; a test still proves RECALL-29: after `ingest --force`, `recall.md` is gone and the existing notes warning is printed.

---

## Data Models

```python
class Flashcard(BaseModel):
    prompt: NonBlank
    answer: NonBlank
    start: float = Field(ge=0)

class QuizItem(BaseModel):
    stem: NonBlank
    choices: list[NonBlank] = Field(min_length=3)
    correct_index: int
    explanation: NonBlank
    start: float = Field(ge=0)

    # after validation: choices unique; 0 <= correct_index < len(choices)

class RecallBatch(BaseModel):          # one model reply
    flashcards: list[Flashcard] = Field(min_length=1)
    quizzes: list[QuizItem] = Field(min_length=1)

class StudyPack(BaseModel):
    video_id: str
    title: str
    source_url: str
    language_code: str
    summary: NonBlank
    takeaways: list[NonBlank] = Field(min_length=1)
    topics: list[Topic] = Field(min_length=1)
    flashcards: list[Flashcard] = []
    quizzes: list[QuizItem] = []
```

Location: `src/youtube_notes/notes/models.py`. Models ignore unknown keys, so extra fields from the model are dropped. `StudyPack.topics` keeps `min_length=1`, so a pack with zero topics fails load and maps to RECALL-15.

---

## Error Handling

`RecallService.run` catches every exception after step 1 and returns a `RecallResult` with `ok=False`; the CLI never sees a traceback. Exceptions not named in the order of operations become `Recall generation failed`. Because writes happen only in step 8, a failure in steps 1-7 writes nothing; the store's restore covers step 8.

| Condition | Result |
| --- | --- |
| Invalid URL | RECALL-24 |
| Missing `study_pack.json` | RECALL-14 |
| Invalid pack or empty topics | RECALL-15 |
| Recall exists, no `--force` | RECALL-16 |
| Missing model or key | RECALL-21, RECALL-23 |
| Invalid reply after retry | RECALL-13 |
| Provider error | RECALL-25 |
| `PackChanged`, `StoreLocked`, other publish failure | `Recall generation failed` |

---

## Must never

| # | Mechanism |
| --- | --- |
| N1 | `parse_reply` validates every reply through Pydantic and `finish_reason`; `QuizItem` rejects a bad choice list or index; `RecallStore.publish` re-reads `study_pack.json` through `StudyPack` before renaming. The CLI exits 0 only when `publish` returns (RECALL-12, RECALL-13). |
| N2 | `QuizItem` requires at least three unique stripped choices and a `correct_index` in range; a failing item is `InvalidReply`, retried once, then RECALL-13 (RECALL-06). |
| N3 | `check_batch` rejects any item whose `start` is not a topic `start` in its batch, before the pack is written; the prompt gives the exact values to copy (RECALL-07). `publish` re-reads `study_pack.json` under the lock and refuses when it changed since step 2, so starts are never published against a different pack. |
| N4 | The service reads only `study_pack.json`. `RecallStore` writes only `study_pack.json`, `recall.md`, and its own temp and backup directories (RECALL-19). |
| N5 | A batch that fails after its retry returns RECALL-13 or RECALL-28; there is no skip path. Coverage is checked per batch and again after the merge (RECALL-09). |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| --- | --- | --- | --- |
| Packs already on disk have no `flashcards` or `quizzes` keys | `output/WRlfwBof66s/study_pack.json` | Recall would treat a real lecture as invalid notes | Default both lists to `[]` on `StudyPack` |
| `notes --force` today rewrites only `study_pack.json` and `notes.md` | `src/youtube_notes/notes/store.py:8` | A leftover `recall.md` would describe the old pack | Back up `recall.md` with the notes pair, leave it unrestored on success, restore it if publish fails; write empty recall lists |
| Notes CLI prints no warnings today | `src/youtube_notes/cli.py:70-79` | RECALL-22's warning would never appear | Add `NotesResult.warnings` and print them like ingest |
| `test_notes.py` lists directory names after a notes run | `tests/test_notes.py:652` | Empty recall lists change pack JSON; the file list stays the same until recall runs | Notes tests that snapshot pack keys gain the two empty lists in the slice that extends `StudyPack` |
| Ollama can truncate a long prompt without an error | Ollama server default | A batch is partly ignored; items still validate | `RECALL_CHARS = 12000` and per-topic coverage so a skipped topic fails the batch |
| A local model on CPU can take minutes per batch | `OpenAICompatibleClient` | A 300-second timeout ends the run | Existing `LlmTimeout` maps to RECALL-25; reuse `REQUEST_TIMEOUT` |
| No live LLM in the default suite | tests | Prompt quality is unproven offline | Service tests inject `FakeLlmClient`; live calls stay out of the default suite |

---

## Tech Decisions

| Decision | Choice | Rationale |
| --- | --- | --- |
| Package | `src/youtube_notes/recall/` beside `notes/` | Same ports-and-adapters layout (AD-001) |
| Models live on `StudyPack` | `flashcards` and `quizzes` on the notes pack | User chose to write recall items into `study_pack.json` |
| Generation flow | One request per topic batch returning both lists | Coverage is per topic; one retry path |
| Request timeout | Existing 300 seconds | Same local-model constraint as notes |
| Batch limit | `RECALL_CHARS = 12000` | Same order of size as notes `SUMMARY_CHARS` |
| Structured output | Prompted JSON plus Pydantic; no `response_format` | Same as notes; not every host supports JSON schema |
