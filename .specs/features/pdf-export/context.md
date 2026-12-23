# PDF Export Context

**Gathered:** 2026-12-23
**Spec:** `.specs/features/pdf-export/spec.md`
**Status:** Spec approved; design reviewed; waiting for tasks approval

---

## Feature Boundary

`youtube-notes export <url>` reads the saved `study_pack.json`, renders one A4 PDF with notes, takeaways, flashcards, and quizzes, and writes `./output/<video_id>/study.pdf`. Markdown stays as `notes` and `recall` already write it. Caching, `--refresh`, and a config file belong to Phase 5.

---

## Implementation Decisions

### Scope

- One PDF with notes, takeaways, flashcards, and quizzes.

### Command

- Separate `youtube-notes export <url>` that reads the saved pack and writes PDF, leaving Markdown as it is.

### Source

- From `study_pack.json`, the same validated model Markdown uses.

### Missing recall

- Fail and tell the student to run `youtube-notes recall <url>` first.

### Filename

- `./output/<video_id>/study.pdf`

### Answers

- Questions first, answers in a later section, same as `recall.md`.

### Timestamps

- Same `m:ss` / `h:mm:ss` labels and clickable `youtu.be` links as Markdown.

### Page size

- A4.

### Existing PDF

- Refuse and exit 1 unless `--force` is passed, same as notes and recall.

### Stale PDF

- When `notes --force` or `recall --force` replaces the content a PDF was built from, delete the PDF and warn to export again.

### Markdown and CLI

- Print `./output/<video_id>/study.pdf` on success.
- Missing notes: `No study notes found for video <video_id>; run youtube-notes notes <url> first`.
- Invalid notes: `Study notes for video <video_id> are invalid; run youtube-notes notes <url> --force`.
- Missing recall: `No recall items found for video <video_id>; run youtube-notes recall <url> first`.
- Read only `study_pack.json`; Markdown files are not required.
- English section headings matching Markdown.

### Failed write

- Leave no new PDF and keep any previous `study.pdf`.

### `ingest --force`

- Keep the current study-notes warning.

### Stale-PDF warning

- `Warning: removed PDF for <video_id>; run youtube-notes export <url> to regenerate`

### Must never

- Exit 0 or write a PDF that is empty or unreadable.
- Change or delete `study_pack.json`, `transcript.json`, `metadata.json`, `notes.md`, or `recall.md`.
- Call the LLM or regenerate notes.
- Put flashcard answers or quiz answers in the question sections.
- Leave a partial PDF after a failed export.

### Agent's Discretion

- PDF engine, fonts, margins, and heading styles: Design.

### Declined / Undiscussed Gray Areas → Assumptions

None - the remaining CLI and failure-path questions were asked and answered (Q12-Q21).

---

## Specific References

- Original project request, 2026-12-21: Markdown and PDF as the final export formats; preserve timestamps whenever possible.
- Roadmap Phase 4: PDF exporter that reads `study_pack.json`; printable layout for notes, takeaways, flashcards, and quizzes; Markdown and PDF derived from the same validated model; exporter failures leave the JSON pack intact.

---

## Deferred Ideas

- Transcript cache, `--refresh`, config file (Phase 5)
- Custom branding, LaTeX theses, EPUB
- Spaced-repetition scheduling and a scoring UI
