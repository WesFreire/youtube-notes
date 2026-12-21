# Transcript Ingest Context

**Gathered:** 2026-12-21
**Spec:** `.specs/features/transcript-ingest/spec.md`
**Status:** Ready for design after spec approval

---

## Feature Boundary

This feature takes one YouTube video URL and writes a timestamped transcript plus metadata under `./output/<video_id>/`. Study notes, LLM calls, flashcards, quizzes, Markdown, and PDF belong to later features.

---

## Implementation Decisions

### First feature scope

- Transcript ingest only.

### CLI success output

- Write `./output/<video_id>/transcript.json` and `metadata.json`.
- Print the directory path.

### Caption language

- Prefer English, then the first available track.
- `--language` overrides that preference.

### Existing output

- Refuse and exit non-zero unless `--force` is passed.

### Must never

- Save captions under the wrong video id.
- Exit 0 with an empty or missing transcript.
- Drop start/duration from stored snippets.
- Leave a half-written output directory after a failed fetch.

### Language override miss

- Exit 1 and write nothing.

### Playlist URLs

- Reject as an invalid video URL.

### oEmbed failure

- Save the transcript, use the video id as title and channel, warn on stderr, exit 0.

### CLI command

- `youtube-notes ingest <url>`

### Track type, output root, exit code

- Prefer the manually created track when both exist.
- Write `./output/<video_id>/` under the current working directory.
- Exit `1` for every failure.

### Agent's Discretion

None yet.

### Declined / Undiscussed Gray Areas → Assumptions

None - discussion stayed within feature scope.

---

## Specific References

No specific requirements - open to standard approaches.

---

## Deferred Ideas

- Study notes, summary, takeaways, flashcards, quizzes
- Markdown and PDF export
- LLM provider choice
- Playlist or channel ingest
