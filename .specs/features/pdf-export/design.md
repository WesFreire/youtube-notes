# PDF Export Design

**Spec**: `.specs/features/pdf-export/spec.md`
**Status**: Draft
**Reviewed**: review.md

---

## Architecture Overview

A new `export` subcommand calls one `ExportService`. The service reads the `study_pack.json` that `notes` and `recall` saved, refuses a pack with no flashcards or quizzes, renders one A4 PDF from that model, checks the bytes, and hands them to an `ExportStore` that publishes `study.pdf` under the same per-video lock ingest, notes, and recall use. Export never builds an `LlmClient` (PDF-12). Tests call the real renderer; there is no PDF fake.

```mermaid
sequenceDiagram
    participant User
    participant CLI
    participant Export as ExportService
    participant Files as ./output/<id>/
    participant Store as ExportStore
    User->>CLI: youtube-notes export URL [--force]
    CLI->>Export: run(url, force)
    Export->>Export: parse video id (PDF-13)
    Export->>Files: read study_pack.json (PDF-09, PDF-10)
    Export->>Export: refuse empty flashcards or quizzes (PDF-15)
    Export->>Files: refuse if study.pdf exists and not force (PDF-17)
    Export->>Export: render A4 PDF, check %PDF, pages, and title (PDF-04, PDF-05)
    Export->>Store: publish study.pdf under lock (PDF-14, PDF-18)
    Export-->>CLI: study.pdf path or mapped error
    CLI-->>User: stdout path or one stderr line
```

Every rule - pack checks, layout, timestamps, answer separation, A4, PDF validity, error mapping - runs in `src/youtube_notes/export/`, which the unit tests call directly. The CLI only forwards arguments and maps the result to exit code and output, as `recall` does.

`notes --force` and `recall --force` keep their current commands. Each gains a PDF warning and drops `study.pdf` in the same locked publish (PDF-19, PDF-20). Ingest already replaces the whole directory; its warning stays as the user chose (PDF-21).

---

## Code Reuse Analysis

### Existing Components to Leverage

| Component | Location | How to Use |
| --- | --- | --- |
| `parse_video_id`, `InvalidVideoUrl` | `src/youtube_notes/ingest/urls.py` | Same URL rules as ING-01 for PDF-01 and PDF-13 |
| `TranscriptStore.lock` | `src/youtube_notes/ingest/store.py` | Same per-video lock as notes and recall |
| `StudyPack`, `Topic`, `Flashcard`, `QuizItem` | `src/youtube_notes/notes/models.py` | Load the pack; empty `flashcards` / `quizzes` default to `[]` |
| `format_time` | `src/youtube_notes/notes/markdown.py` | Same `m:ss` / `h:mm:ss` rule (PDF-07, PDF-08) |
| `RecallStore.load` pattern | `src/youtube_notes/recall/service.py` `_read` | `is_file()` before the lock, then lock, then validate |
| Notes / recall publish temp/backup/restore | `src/youtube_notes/notes/store.py`, `src/youtube_notes/recall/store.py` | Same atomic write for `study.pdf` |
| `NotesResult.warnings` and CLI warning print | `src/youtube_notes/notes/service.py`, `src/youtube_notes/cli.py` | PDF warning on `notes --force`; add the same list to `RecallResult` |
| `seed_pack`, `card`, `quiz`, `workdir` | `tests/conftest.py` | Seed a fixture pack that already holds recall items |

### Integration Points

| System | Integration Method |
| --- | --- |
| Local disk | Read `./output/<video_id>/study_pack.json`; write `study.pdf` in the same directory |
| fpdf2 | `FPDF(format="A4")`, Unicode TTF, `cell`/`multi_cell` links, `output()` bytes |
| pypdf | Tests only: page count, mediabox, extractable text, link annotations |

---

## Components

### CLI

- **Purpose**: Add `youtube-notes export <url> [--force]`, and print the PDF warning when `notes --force` or `recall --force` drops `study.pdf`.
- **Location**: `src/youtube_notes/cli.py`
- **Interfaces**:
  - `export(url: str, force: bool)` - calls `export_service_factory().run(url, force)`; prints `output_path` on success, `error_message` to stderr and exit 1 otherwise
  - `export_service_factory: Callable[[], ExportService]` - module attribute tests replace
  - `recall(...)` - after a successful run, print each `RecallResult.warnings` line to stderr, then the recall path
- **Dependencies**: ExportService, NotesService, RecallService
- **Reuses**: the `notes` command's result handling

### Export service

- **Purpose**: Run the use case in the order below.
- **Location**: `src/youtube_notes/export/service.py`
- **Interfaces**:
  - `ExportService(store: ExportStore)`
  - `ExportService.run(url: str, force: bool) -> ExportResult`
  - `ExportResult`: `ok: bool`, `output_path: str | None`, `error_message: str | None`
- **Dependencies**: URL parser, PDF renderer, ExportStore
- **Reuses**: `parse_video_id`

Order of operations - every check before any write:

1. Parse the video id (PDF-13).
2. If `./output/<video_id>/study_pack.json` is not a file, PDF-09, with no lock: `TranscriptStore.lock` opens `./output/.lock-<video_id>` for write and raises `FileNotFoundError` when `./output` does not exist. When the file is present, hold `transcripts.lock(video_id)` only for the read: if the file is gone, PDF-09. If it fails `StudyPack` validation or `topics` is empty, PDF-10. Keep the raw bytes of `study_pack.json` for step 6.
3. If `flashcards` is empty or `quizzes` is empty, PDF-15.
4. If `study.pdf` exists and `force` is false, PDF-17.
5. `render_pdf(pack)` returns bytes. Open those bytes with `pypdf.PdfReader`. If they do not start with `%PDF`, the reader reports zero pages, or the concatenated extractable text lacks the pack `title`, return `PDF export failed` and write nothing (PDF-05, N1). `FPDFUnicodeEncodingException` and any other render error also return `PDF export failed`.
6. `store.publish(video_id, pdf_bytes, force, pack_bytes)`; `OutputExists` returns the PDF-17 message; `PackChanged` and any other exception return `PDF export failed`.
7. Return `output_path="./output/<video_id>/study.pdf"` (PDF-03).

The service constructs no LLM client and reads no model settings (PDF-12). It opens no handle on `transcript.json`, `metadata.json`, `notes.md`, or `recall.md` (PDF-11, PDF-16, PDF-22).

### PDF renderer

- **Purpose**: Render A4 PDF bytes from a validated `StudyPack` that already holds recall items.
- **Location**: `src/youtube_notes/export/pdf.py`
- **Interfaces**:
  - `render_pdf(pack: StudyPack) -> bytes`
- **Dependencies**: fpdf2, StudyPack, `format_time`, bundled fonts
- **Reuses**: `format_time` from `notes.markdown`

`FPDF(orientation="P", unit="mm", format="A4")`. Load `DejaVuSans.ttf` and `DejaVuSans-Bold.ttf` with `importlib.resources.files("youtube_notes.export").joinpath("fonts")`, then register them as regular and bold. Margins 18 mm. Body 11 pt, headings 16 / 13 / 12 pt.

Layout, top to bottom (PDF-06, PDF-07, PDF-08):

1. Title as stored, bold.
2. `source_url` as stored, clickable to that URL.
3. Heading `Summary`, then `summary` as stored.
4. Heading `Key Takeaways`, then each takeaway as a bullet, as stored.
5. For each topic in pack order: heading `<title> <time> <url>` where `<time>` is `format_time(start)` and `<url>` is `https://youtu.be/<video_id>?t=<int(start)>`; the time and the URL are one clickable link to that URL. Then `explanation`, then each subtopic title and explanation, then `Definitions` as `<term>: <definition>`, `Key concepts`, and `Examples` when those lists are non-empty. Labels `Definitions`, `Key concepts`, and `Examples` match Markdown.
6. Heading `Flashcards`. For flashcard `i` (1-based): `<i>. <prompt> <time> <url>` with the same time and URL rule as a topic. No answer.
7. Heading `Quiz`. For quiz item `i`: `<i>. <stem> <time> <url>`, then `- A. <choice>` and so on. No correct letter and no explanation.
8. Heading `Answers`. Subheading `Flashcards` and `<i>. <answer>` per card. Subheading `Quiz` and `<i>. <letter>. <correct choice> — <explanation>` per item. Choice letters run `A`, `B`, `C`, … from index 0.

Every pack field is written with the string stored on the pack, including internal spaces and newlines (PDF-06). `multi_cell` wraps long lines. A new page starts when the next block would pass the bottom margin.

The URL is visible text so PDF-07's extractable-text check can find `https://youtu.be/<video_id>?t=<seconds>`, and the same run is a link annotation so the timestamp is clickable (Q7).

`render_pdf` returns `bytes(pdf.output())`.

### Export store

- **Purpose**: Publish `study.pdf`, or leave the previous file untouched.
- **Location**: `src/youtube_notes/export/store.py`
- **Interfaces**:
  - `ExportStore(output_root: Path, transcripts: TranscriptStore)`
  - `ExportStore.pack_path(video_id: str) -> Path`
  - `ExportStore.pdf_path(video_id: str) -> Path`
  - `ExportStore.pdf_exists(video_id: str) -> bool`
  - `ExportStore.load_pack(video_id: str) -> tuple[StudyPack, bytes]` - raises `FileNotFoundError` or a validation/JSON error
  - `ExportStore.publish(video_id: str, pdf_bytes: bytes, force: bool, pack_bytes: bytes) -> Path`
- **Dependencies**: `TranscriptStore.lock`
- **Reuses**: the notes store's lock, temp, backup, and restore pattern

Publish path, all inside `./output/<video_id>/` while holding `transcripts.lock(video_id)`:

1. If `study_pack.json` no longer exists or its bytes differ from `pack_bytes`, raise `PackChanged`: notes or recall replaced the pack while the PDF was rendered. If `study.pdf` exists and `force` is false, raise `OutputExists`.
2. Create `.export-tmp-<pid>/`, write `study.pdf` into it, and confirm the file starts with `%PDF`.
3. If `study.pdf` already exists, rename it into `.export-bak-<pid>/`.
4. Rename `study.pdf` from the temp directory into place.
5. Delete the temp and backup directories with `ignore_errors=True`, matching notes and recall, so cleanup cannot fail a completed publish.

On any failure in steps 2-4: remove a new `study.pdf` already renamed into place, move a backed-up file back, delete the temp and backup directories with `ignore_errors=True`, and re-raise (PDF-14, N5). The store opens no handle on `study_pack.json` except to compare bytes, and none on `transcript.json`, `metadata.json`, `notes.md`, or `recall.md` (PDF-11).

### Notes changes for PDF-19

- **Purpose**: Drop a stale PDF when notes are regenerated, and tell the user.
- **Location**: `src/youtube_notes/notes/store.py`, `src/youtube_notes/notes/service.py`
- **Interfaces**:
  - `NotesStore.publish` - `study.pdf` joins the same locked publish as the notes pair and `recall.md`. If it exists, rename it into `.notes-bak-<pid>/`. After the new pair is in place, leave `study.pdf` unrestored so it is gone. If publish fails, restore `study.pdf` with the previous files. Return `(dropped_recall, dropped_pdf)`.
  - `NotesService._run` - unpack `dropped_recall, dropped_pdf = self.store.publish(...)`. Append the RECALL-22 warning only when `dropped_recall` is true. Append `Warning: removed PDF for <video_id>; run youtube-notes export <url> to regenerate` only when `dropped_pdf` is true.
- **Dependencies**: none
- **Reuses**: the existing notes `--force` replace path

A notes run without `--force` still refuses on existing `study_pack.json` (NOTE-19) and never reaches this path. A first notes run has no PDF, so it prints no PDF warning.

### Recall changes for PDF-20

- **Purpose**: Drop a stale PDF when recall items are regenerated, and tell the user.
- **Location**: `src/youtube_notes/recall/store.py`, `src/youtube_notes/recall/service.py`, `src/youtube_notes/cli.py`
- **Interfaces**:
  - `RecallStore.publish` - `study.pdf` joins the same locked publish as `study_pack.json` and `recall.md`. If it exists, rename it into `.recall-bak-<pid>/`. After the new pair is in place, leave `study.pdf` unrestored. If publish fails, restore `study.pdf` with the previous pair. Return whether a PDF was dropped.
  - `RecallService._run` - when `publish` reports a dropped PDF, append the PDF-20 warning on `RecallResult.warnings` before returning success
  - `RecallResult.warnings: list[str]` - holds that warning when a PDF was dropped
- **Dependencies**: none
- **Reuses**: the existing recall `--force` replace path

A recall run without `--force` still refuses on existing recall (RECALL-16) and never reaches this path.

### Ingest and PDF-21

`TranscriptStore.write(..., force=True)` already renames the whole `./output/<video_id>/` directory away, which removes `study.pdf`. `removed_notes` becomes true when `study_pack.json`, `notes.md`, `recall.md`, or `study.pdf` exists, so a leftover PDF still prints the NOTE-25 warning. The warning text stays the NOTE-25 string, as Q18 chose.

---

## Data Models

No new Pydantic model. Export reads `StudyPack` as notes and recall already write it.

Fonts live in `src/youtube_notes/export/fonts/`: `DejaVuSans.ttf`, `DejaVuSans-Bold.ttf`, and the DejaVu license text. Hatchling includes those files with the package.

`pyproject.toml` gains runtime `fpdf2` and `pypdf`. Export uses `pypdf` before publish to enforce PDF-05; tests use the same reader.

---

## Error Handling

`ExportService.run` catches every exception after step 1 and returns an `ExportResult` with `ok=False`; the CLI never sees a traceback. Exceptions not named in the order of operations become `PDF export failed`. Because writes happen only in step 6, a failure in steps 1-5 writes nothing; the store's restore covers step 6.

| Condition | Result |
| --- | --- |
| Invalid URL | PDF-13 |
| Missing `study_pack.json` | PDF-09 |
| Invalid pack or empty topics | PDF-10 |
| Empty flashcards or quizzes | PDF-15 |
| PDF exists, no `--force` | PDF-17 |
| Render error, missing glyph, invalid PDF bytes | `PDF export failed` |
| `PackChanged`, `StoreLocked`, other publish failure | `PDF export failed` |

---

## Must never

| # | Mechanism |
| --- | --- |
| N1 | Before publish, `PdfReader` opens the rendered bytes and the run is refused unless the bytes start with `%PDF`, there is at least one page, and extractable text includes the pack title. The store writes those bytes only after that check. The CLI exits 0 only when `publish` returns (PDF-05). |
| N2 | The service reads only `study_pack.json`. `ExportStore` writes only `study.pdf` and its own temp and backup directories (PDF-11). |
| N3 | `ExportService` takes no `llm_factory` and never imports `notes.llm` or `notes.settings` (PDF-12). |
| N4 | The renderer writes flashcard answers and quiz answers only under `Answers`, after `Flashcards` and `Quiz` (PDF-08). |
| N5 | Publish writes to a temp directory, then renames. On failure it restores the previous `study.pdf` and deletes the temp file (PDF-14). |

---

## Risks & Concerns

| Concern | Location (file:line) | Impact | Mitigation |
| --- | --- | --- | --- |
| Built-in PDF fonts cover only Latin-1 | fpdf2 Unicode docs | A lecture with Greek, Cyrillic, or other non-Latin-1 text would fail or drop glyphs | Bundle DejaVu Sans; a missing glyph fails the run and writes nothing |
| DejaVu does not cover CJK | DejaVu character set | A Chinese or Japanese pack cannot render | Fail closed with `PDF export failed`; CJK fonts stay out of this feature |
| `notes --force` today rewrites pack, `notes.md`, and `recall.md` | `src/youtube_notes/notes/store.py:54` | A leftover `study.pdf` would describe the old pack | Back up `study.pdf` with those files, leave it unrestored on success, restore it if publish fails |
| `recall --force` today rewrites pack and `recall.md` | `src/youtube_notes/recall/store.py:51` | Same stale-PDF risk | Same backup/restore for `study.pdf` |
| Recall CLI prints no warnings today | `src/youtube_notes/cli.py:97-106` | PDF-20's warning would never appear | Add `RecallResult.warnings` and print them like notes |
| Ingest `removed_notes` ignores `study.pdf` | `src/youtube_notes/ingest/store.py:64-66` | A directory that held only a PDF would be replaced with no warning | Count `study.pdf` in `removed_notes`; keep the NOTE-25 text |
| `pypdf` extract_text order is not a layout guarantee | pypdf extract-text docs | A layout-mode assertion could flake | Assert substring presence and section order on concatenated page text; assert URIs on link annotations |
| Tests that snapshot directory names | `tests/test_notes.py:651`, `tests/test_recall.py:628` | A successful export adds `study.pdf`; notes/recall `--force` tests that never created a PDF stay the same | Export tests own the new name; notes/recall tests gain `study.pdf` only in the slices that drop it |
| Hatchling may omit non-Python files | `pyproject.toml:24-25` | The wheel would miss the fonts | Keep fonts inside `src/youtube_notes/export/fonts/`; `render_pdf` loads them with `importlib.resources` from `youtube_notes.export` |

---

## Tech Decisions

| Decision | Choice | Rationale |
| --- | --- | --- |
| Package | `src/youtube_notes/export/` beside `notes/` and `recall/` | Same layout as the other commands |
| PDF engine | fpdf2 | Pure Python, A4 default, Unicode TTF, link annotations, `output()` bytes; WeasyPrint needs native libraries |
| Reader | pypdf, runtime | Pre-publish PDF-05 check; tests also read mediabox, extractable text, and link URIs |
| Fonts | Bundled DejaVu Sans regular and bold | Redistributable; covers Portuguese and other Latin text without system fonts |
| Page size | A4, as fpdf2 `format="A4"` | Q8 |
| Timestamp rendering | Visible `m:ss` / `h:mm:ss` plus the `youtu.be` URL, both clickable | PDF-07 asks extractable text to contain the link; Q7 asks for a clickable link |
| Export dependencies | No LLM, no settings, no `.env` | PDF-12; export needs no API key |
| Failure text | `PDF export failed` | Spec names no message for a render or publish failure |
| A4 proof | Each page mediabox within 1 pt of 595.28 × 841.89 | PDF user space is points; A4 is 210 mm × 297 mm |
