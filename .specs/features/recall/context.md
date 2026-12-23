# Recall Context

**Gathered:** 2026-12-22
**Spec:** `.specs/features/recall/spec.md`
**Status:** Spec approved; design reviewed; waiting for tasks approval

---

## Feature Boundary

`youtube-notes recall <url>` reads the saved `study_pack.json`, asks an OpenAI-compatible LLM for flashcards and quizzes generated from those notes, validates the result, writes the items back into `study_pack.json`, and writes a Markdown file with questions first and answers later. PDF, spaced repetition, and a scoring UI belong to later features.

---

## Implementation Decisions

### Scope

- Flashcards and quizzes together, as in the roadmap.

### Command

- Separate `youtube-notes recall <url>` that reads `./output/<video_id>/study_pack.json` and fails if notes have not been generated.

### Source

- Generate from the saved study notes, so cards and questions cite the same topics and timestamps.

### Output

- Write flashcards and quizzes into `study_pack.json`, plus a Markdown file with questions first and answers later.

### Shape

- Flashcards: prompt and answer.
- Quizzes: stem, at least 3 choices, one correct answer, and an explanation.

### Timestamps

- Required on every card and quiz item, equal to a topic start in the study pack, with a `youtu.be` link in Markdown.

### Coverage

- At least one flashcard and one quiz item per topic.

### Language

- The same language as the study pack.

### Existing recall

- Refuse and exit 1 unless `--force` is passed, same as notes.

### `notes --force`

- Replace the notes and drop the recall items, and print a warning to regenerate them.

### Invalid model output

- Retry once with the validation error, then exit 1 and write nothing.

### Markdown and CLI

- Write `./output/<video_id>/recall.md`.
- Print that path on success.
- Missing notes: `No study notes found for video <video_id>; run youtube-notes notes <url> first`.
- Invalid notes: `Study notes for video <video_id> are invalid; run youtube-notes notes <url> --force`.
- Existing recall: refuse when the pack already has flashcards or quizzes, or `recall.md` exists.

### Failed write

- Leave no new recall items and keep the previous pack and Markdown.

### `ingest --force`

- Keep the current study-notes warning.

### Model settings

- Same variables and `./.env` rules as `notes`.

### Must never

- Exit 0 or write recall output that failed validation.
- A quiz item with fewer than 3 choices, duplicate choices, or a correct index out of range.
- A timestamp that matches no topic start in the study pack.
- Change or delete `transcript.json`, `metadata.json`, or `notes.md`.
- Silently drop a card or question that failed validation.

### Agent's Discretion

- Prompt wording, request size limit, request timeout: Design.

### Declined / Undiscussed Gray Areas → Assumptions

None - the remaining CLI and failure-path questions were asked and answered (Q13-Q20).

---

## Specific References

- Original project request, 2026-12-21: flashcards as questions and answers; quizzes as multiple-choice with correct answers and explanations; preserve timestamps whenever possible.
- Roadmap Phase 3: generate recall items from the notes, not from a second pass over the raw transcript.

---

## Deferred Ideas

- PDF export (Phase 4)
- Transcript cache, `--refresh`, config file (Phase 5)
- Spaced-repetition scheduling and a scoring UI
