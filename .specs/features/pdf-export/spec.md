# PDF Export Specification

**Approved**: 2026-12-23 - user: "approved"

## Problem Statement

A student can save notes, flashcards, and quizzes as JSON and Markdown, but those files are awkward to print or read offline as one study booklet. This feature renders the saved study pack as one A4 PDF whose notes and recall items keep the same timestamps and whose answers stay in a later section.

## Goals

- [ ] Turn `./output/<video_id>/study_pack.json` into a non-empty, readable `study.pdf`
- [ ] The PDF holds the pack's notes, takeaways, flashcards, and quizzes, with the same timestamp links as Markdown
- [ ] Export never regenerates content and never changes the JSON pack

## Out of Scope

| Feature | Reason |
| --- | --- |
| Regenerating notes or recall items | Q3: export reads the saved pack |
| A `--format` flag on `notes` or `recall` | Q2: separate `export` command |
| Notes-only PDF, or two PDFs | Q1: one combined PDF; Q4: recall is required |
| Custom branding, LaTeX theses, EPUB | Roadmap Phase 4 out of scope |
| Transcript cache, `--refresh`, config file | Roadmap Phase 5 |
| US Letter page size | Q8: A4 |

---

## Must never

| # | Must never | Criterion |
| --- | --- | --- |
| N1 | Exit 0 or write a PDF that is empty or unreadable | PDF-05 |
| N2 | Change or delete `study_pack.json`, `transcript.json`, `metadata.json`, `notes.md`, or `recall.md` | PDF-11 |
| N3 | Call the LLM or regenerate notes | PDF-12 |
| N4 | Put flashcard answers or quiz answers in the question sections | PDF-08 |
| N5 | Leave a partial PDF after a failed export | PDF-14 |

## External behavior

None - export reads local files and writes a local PDF; no third party is called.

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --- | --- | --- | --- |

**Open questions:** none - all resolved or logged above.

## Answers

- Q1 scope: "One PDF with notes, takeaways, flashcards, and quizzes (Recommended)" - criteria PDF-02, PDF-06, PDF-07, PDF-08; Out of Scope notes-only PDF, two PDFs
- Q2 command: "A separate `youtube-notes export <url>` that reads the saved pack and writes PDF, leaving Markdown as it is (Recommended)" - criteria PDF-01, PDF-16; Out of Scope a `--format` flag on `notes` or `recall`
- Q3 source: "From `study_pack.json`, the same validated model Markdown uses (Recommended)" - criteria PDF-01, PDF-06; Out of Scope regenerating notes or recall items
- Q4 missing recall: "Fail and tell the student to run `youtube-notes recall <url>` first (Recommended)" - criterion PDF-15; Out of Scope notes-only PDF
- Q5 filename: "`./output/<video_id>/study.pdf` (Recommended)" - criterion PDF-02
- Q6 answers: "Questions first, answers in a later section, same as `recall.md` (Recommended)" - criterion PDF-08
- Q7 timestamps: "Yes: the same `m:ss` / `h:mm:ss` labels and clickable `youtu.be` links as Markdown (Recommended)" - criteria PDF-07, PDF-08
- Q8 page size: "A4 (Recommended)" - criterion PDF-04; Out of Scope US Letter
- Q9 existing PDF: "Refuse and exit 1 unless `--force` is passed, same as notes and recall (Recommended)" - criteria PDF-17, PDF-18
- Q10 stale PDF: "Delete the PDF and warn to export again (Recommended)" - criteria PDF-19, PDF-20
- Q11 must never: "Exit 0 or write a PDF that is empty or unreadable (Recommended)" - Must never N1, criterion PDF-05
- Q12 success stdout: "`./output/<video_id>/study.pdf` (Recommended)" - criterion PDF-03
- Q13 missing study pack: "Exit 1, print `No study notes found for video <video_id>; run youtube-notes notes <url> first`, and write no PDF (Recommended)" - criterion PDF-09
- Q14 invalid study pack: "Exit 1, print `Study notes for video <video_id> are invalid; run youtube-notes notes <url> --force`, and write no PDF (Recommended)" - criterion PDF-10
- Q15 missing recall message: "Exit 1, print `No recall items found for video <video_id>; run youtube-notes recall <url> first`, and write no PDF (Recommended)" - criterion PDF-15
- Q16 Markdown files: "Read only `study_pack.json`; Markdown files are not required (Recommended)" - criteria PDF-01, PDF-22
- Q17 failed write: "Leave no new PDF and keep any previous `study.pdf`, as notes does (Recommended)" - criterion PDF-14; Must never N5
- Q18 `ingest --force` with a PDF: "Keep the current warning `Warning: removed study notes for <video_id>; run youtube-notes notes <url> to regenerate` (Recommended)" - criterion PDF-21
- Q19 stale-PDF warning: "`Warning: removed PDF for <video_id>; run youtube-notes export <url> to regenerate` (Recommended)" - criteria PDF-19, PDF-20
- Q20 section headings: "The same English headings as Markdown: `Summary`, `Key Takeaways`, `Flashcards`, `Quiz`, `Answers` (Recommended)" - criteria PDF-07, PDF-08
- Q21 must never: "Change or delete `study_pack.json`, `transcript.json`, `metadata.json`, `notes.md`, or `recall.md` (Recommended)" - Must never N2, criterion PDF-11
- Q21 must never: "Call the LLM or regenerate notes (Recommended)" - Must never N3, criterion PDF-12
- Q21 must never: "Put flashcard answers or quiz answers in the question sections (Recommended)" - Must never N4, criterion PDF-08
- Q21 must never: "Leave a partial PDF after a failed export (Recommended)" - Must never N5, criterion PDF-14

## User Stories

### P1: Export the saved study pack as a printable PDF ⭐ MVP

**User Story**: As a student, I want one printable PDF of a lecture's notes, flashcards, and quiz, so I can review offline and jump back to the matching moment in the video.

**Why P1**: This is the last student-facing export the original request named.

**Acceptance Criteria**:

1. **PDF-01** WHEN the user runs `youtube-notes export <url>` with a URL that ING-01 accepts THEN the system SHALL read `study_pack.json` from `./output/<video_id>/`
2. **PDF-02** WHEN export succeeds THEN the system SHALL write `./output/<video_id>/study.pdf`
3. **PDF-03** WHEN export succeeds THEN the system SHALL print `./output/<video_id>/study.pdf` to stdout and exit 0
4. **PDF-04** WHEN export succeeds THEN `study.pdf` SHALL be an A4 PDF
5. **PDF-05** WHEN export succeeds THEN `study.pdf` SHALL start with `%PDF`, contain at least one page, and yield extractable text that includes the pack's `title`
6. **PDF-06** WHEN export succeeds THEN the extractable text of `study.pdf` SHALL include the pack's `title`, `source_url`, `summary`, every takeaway, every topic title, every topic explanation, every subtopic title and explanation, every definition term and definition, every key concept, every example, every flashcard prompt and answer, and every quiz stem, choice, correct choice, and explanation, each as stored on the pack
7. **PDF-07** WHEN export succeeds THEN the extractable text of `study.pdf` SHALL contain, in this order: the title, `Summary`, `Key Takeaways`, each topic, `Flashcards`, `Quiz`, and `Answers`; each topic title SHALL include the topic `start` as `m:ss` below one hour and `h:mm:ss` from one hour, and a link to `https://youtu.be/<video_id>?t=<seconds>` where `<seconds>` is `start` rounded down
8. **PDF-08** WHEN export succeeds THEN each flashcard prompt and quiz stem in `study.pdf` SHALL include the same time label and `youtu.be` link as PDF-07 for that item's `start`; the Flashcards and Quiz sections SHALL NOT include flashcard answers, quiz correct letters, or quiz explanations; the Answers section SHALL list each flashcard answer and each quiz item's correct letter, correct choice, and explanation
9. **PDF-09** IF `./output/<video_id>/study_pack.json` does not exist THEN the system SHALL exit 1, print `No study notes found for video <video_id>; run youtube-notes notes <url> first` to stderr, where `<url>` is the URL the user passed, and write no PDF
10. **PDF-10** IF `study_pack.json` fails StudyPack validation or holds zero topics THEN the system SHALL exit 1, print `Study notes for video <video_id> are invalid; run youtube-notes notes <url> --force` to stderr, where `<url>` is the URL the user passed, and write no PDF
11. **PDF-11** The system SHALL leave `study_pack.json`, `transcript.json`, `metadata.json`, `notes.md`, and `recall.md` byte-for-byte unchanged on every run
12. **PDF-12** The system SHALL make no model request on every `export` run
13. **PDF-13** IF the URL is not a supported YouTube video URL THEN the system SHALL exit 1, print `Invalid YouTube video URL` to stderr, and write no PDF
14. **PDF-14** IF the run fails after it starts writing THEN the system SHALL leave no new `study.pdf` and SHALL leave any previous `study.pdf` unchanged
15. **PDF-15** IF `study_pack.json` holds an empty `flashcards` list or an empty `quizzes` list THEN the system SHALL exit 1, print `No recall items found for video <video_id>; run youtube-notes recall <url> first` to stderr, where `<url>` is the URL the user passed, and write no PDF
16. **PDF-16** WHEN export succeeds THEN the system SHALL leave `notes.md` and `recall.md` in place when they exist, and SHALL NOT write or rewrite either Markdown file
17. **PDF-17** IF `./output/<video_id>/study.pdf` exists and `--force` is absent THEN the system SHALL exit 1, print `PDF already exists: ./output/<video_id>/study.pdf (pass --force to overwrite)` to stderr, and leave `study.pdf` unchanged
18. **PDF-18** WHERE `--force` is present and `study.pdf` already exists THEN the system SHALL replace `study.pdf` with the new PDF
19. **PDF-19** WHEN `youtube-notes notes <url> --force` replaces a pack for a video that has `study.pdf` THEN the system SHALL remove `study.pdf`, print `Warning: removed PDF for <video_id>; run youtube-notes export <url> to regenerate` to stderr, where `<url>` is the URL the user passed, and exit 0
20. **PDF-20** WHEN `youtube-notes recall <url> --force` replaces recall items for a video that has `study.pdf` THEN the system SHALL remove `study.pdf`, print `Warning: removed PDF for <video_id>; run youtube-notes export <url> to regenerate` to stderr, where `<url>` is the URL the user passed, and exit 0
21. **PDF-21** WHEN `youtube-notes ingest <url> --force` replaces a `./output/<video_id>/` that holds `study.pdf` THEN the system SHALL remove `study.pdf` with the old directory, print `Warning: removed study notes for <video_id>; run youtube-notes notes <url> to regenerate` to stderr, where `<url>` is the URL the user passed, and exit 0
22. **PDF-22** WHEN `study_pack.json` is valid and holds non-empty `flashcards` and `quizzes` lists THEN the system SHALL export successfully even if `notes.md` or `recall.md` is missing

**Independent Test**: Seed `./output/<video_id>/` with a fixture study pack that already holds flashcards and quizzes, run `youtube-notes export <url>`, then confirm `study.pdf` is a non-empty A4 PDF whose extractable text includes the title, topic timestamps with `youtu.be` links, flashcard prompts, quiz stems, and a later Answers section, and that `study_pack.json` is unchanged.

---

**Edge cases are criteria.** Missing or invalid stored notes, missing recall items, a bad URL, an existing PDF, a failed write, and regenerating notes or recall over a PDF are PDF-09, PDF-10, PDF-13 through PDF-15, PDF-17, PDF-14, and PDF-19 through PDF-21.

## Implicit requirements sweep

| Dimension | Covered by |
| --- | --- |
| Input validation & bounds | PDF-01, PDF-10, PDF-13, PDF-15 |
| Failure / partial-failure states | PDF-05, PDF-14 |
| Idempotency / retry / duplicates | PDF-17, PDF-18 |
| Auth boundaries & rate limits | N/A because export makes no model request and needs no API key |
| Concurrency / ordering | PDF-07, PDF-08; concurrent runs on one video N/A because the existing per-video lock is reused in design |
| Data lifecycle / expiry | PDF-19, PDF-20, PDF-21; files otherwise stay until the user deletes them or passes `--force` |
| Observability | N/A because errors print one stderr line and nothing else is requested |
| External-dependency failure | N/A because export calls no third party |
| State-transition integrity | PDF-09, PDF-15, PDF-17, PDF-19, PDF-20, PDF-21 |

## Sources

- Original project request, 2026-12-21 ([project roadmap chat](b8443b23-ed42-4097-a803-65fcc05f0f36)): Markdown and PDF as the final export formats; preserve timestamps whenever possible
- Roadmap Phase 4: PDF exporter that reads `study_pack.json`; printable layout for notes, takeaways, flashcards, and quizzes; Markdown and PDF derived from the same validated model; exporter failures leave the JSON pack intact; out of scope custom branding, LaTeX theses, EPUB
- Q1-Q21 answers above
- Study-notes NOTE-08 and recall RECALL-10 for Markdown layout, timestamps, and answer separation
