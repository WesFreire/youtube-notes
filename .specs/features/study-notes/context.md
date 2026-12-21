# Study Notes Context

**Gathered:** 2026-12-21
**Spec:** `.specs/features/study-notes/spec.md`
**Status:** Spec approved; ready for design

---

## Feature Boundary

`youtube-notes notes <url>` reads the transcript and metadata that ingest saved under `./output/<video_id>/`, asks an OpenAI-compatible LLM for topic notes, a summary, and key takeaways, validates the result, and writes `study_pack.json` and `notes.md`. Flashcards, quizzes, PDF, and caching belong to later features.

---

## Implementation Decisions

### Scope

- Notes, summary, takeaways, `study_pack.json`, and Markdown in one feature.

### Provider

- Any OpenAI-compatible API, configured by env vars for key, base URL, and model.

### Command

- Separate `youtube-notes notes <url>` command; fails if ingest has not run.

### Timestamps

- On topics only.

### Notes language

- Same language as the transcript.

### Invalid model output

- Retry once with the validation error, then exit 1 and write nothing.

### Existing study pack

- Refuse and exit 1 unless `--force`.

### Must never

- A timestamp outside the video or matching no snippet.
- Exit 0 or write `study_pack.json` from output that failed validation.
- Change or delete `transcript.json` or `metadata.json`.
- Silently skip part of a long lecture when a chunk fails.

### Agent's Discretion

- Chunk limit, prompt wording, request timeout: Design.

### Declined / Undiscussed Gray Areas → Assumptions

None - half-written output, the required model env var, and the stdout path were asked and answered (Q9-Q11).

---

## Specific References

- Roadmap Phase 2 in the [project roadmap chat](b8443b23-ed42-4097-a803-65fcc05f0f36).

---

## Deferred Ideas

- Flashcards and quizzes (Phase 3)
- PDF export (Phase 4)
- Transcript cache, `--refresh`, config file, progress output (Phase 5)
- Timestamps on subtopics and takeaways
