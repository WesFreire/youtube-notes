# Recall Specification

**Approved**: 2026-12-22 - user: "approved"

## Problem Statement

A student can save topic notes for a lecture, but notes alone do not force recall. This feature turns the saved study pack into flashcards and multiple-choice quizzes, written by an LLM, validated, stored on the same pack, and rendered as Markdown whose questions link back to the topic's moment in the video, with answers kept in a later section.

## Goals

- [ ] Turn `./output/<video_id>/study_pack.json` into validated flashcards and quizzes on that pack, plus a readable Markdown file
- [ ] Every card and quiz item timestamp equals a topic start already in the pack
- [ ] Every topic gets at least one flashcard and one quiz item, or the run fails; never a partial set

## Out of Scope

| Feature | Reason |
| --- | --- |
| PDF export | Roadmap Phase 4 |
| Spaced-repetition scheduling and a scoring UI | Roadmap Phase 3 out of scope |
| Generating recall items from the raw transcript | Q3: generate from the saved study notes |
| Folding recall into the `notes` command | Q2: separate `recall` command |
| A `--notes-language` option or translation | Q8: recall follows the study pack language |
| Transcript cache, `--refresh`, config file | Roadmap Phase 5; `.env` loading already exists from NOTE-26 |
| Streaming output | Not requested |
| Interactive quiz-taking in the CLI | Original request is file output for study |

---

## Must never

| # | Must never | Criterion |
| --- | --- | --- |
| N1 | Exit 0 or write recall output that failed validation | RECALL-12, RECALL-13 |
| N2 | A quiz item with fewer than 3 choices, duplicate choices, or a correct index out of range | RECALL-06 |
| N3 | A timestamp that matches no topic start in the study pack | RECALL-07 |
| N4 | Change or delete `transcript.json`, `metadata.json`, or `notes.md` | RECALL-19 |
| N5 | Silently drop a card or question that failed validation | RECALL-12, RECALL-13 |

## External behavior

| Behavior relied on | Verified by | Evidence |
| --- | --- | --- |
| The `openai` Python SDK reads `OPENAI_API_KEY` and `OPENAI_BASE_URL` from the environment | doc | https://github.com/openai/openai-python README: `api_key=os.environ.get("OPENAI_API_KEY"), # This is the default and can be omitted`; "Or use the `OPENAI_BASE_URL` env var" |
| `POST /v1/chat/completions` returns `choices[].message.content` and `choices[].finish_reason`, where `length` means the token limit cut the output | doc | https://platform.openai.com/docs/api-reference/chat/create : finish_reason "will be stop if the model hit a natural stop point ... length if the maximum number of tokens specified in the request was reached" |
| The SDK raises `AuthenticationError` on 401, `RateLimitError` on 429, `BadRequestError` on 400, `APIConnectionError` on connection failure, and `APITimeoutError` on timeout | doc | openai-python README "Handling errors" table and "Timeouts": "On timeout, an `APITimeoutError` is thrown" |
| The SDK retries connection errors, 408, 409, 429, and 5xx twice by default before raising | doc | openai-python README "Retries": `max_retries` "default is 2" |
| The SDK times out a request after 10 minutes unless `timeout` is set | doc | openai-python README "Timeouts": "By default requests time out after 10 minutes" |
| Ollama serves `/v1/chat/completions` at `http://localhost:11434/v1/`; the API key is required by the client but ignored | doc | https://docs.ollama.com/api/openai-compatibility : `base_url='http://localhost:11434/v1/', api_key='ollama', # required but ignored` |
| Providers do not all support `response_format` JSON schema; the system cannot rely on it | doc | Ollama lists `response_format` as JSON mode only; OpenAI-compatible hosts vary. The spec validates the reply with Pydantic instead (RECALL-12) |

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --- | --- | --- | --- |

**Open questions:** none - all resolved or logged above.

## Answers

- Q1 scope: "Flashcards and quizzes together, as in the roadmap (Recommended)" - criteria RECALL-02, RECALL-04, RECALL-05, RECALL-06; Out of Scope PDF, spaced repetition
- Q2 command: "One command `youtube-notes recall <url>` that reads `./output/<video_id>/study_pack.json` and fails if notes have not been generated (Recommended)" - criteria RECALL-01, RECALL-14; Out of Scope folding recall into `notes`
- Q3 source: "From the saved study notes, so they cite the same topics and timestamps (Recommended)" - criteria RECALL-01, RECALL-07, RECALL-08; Out of Scope generating from the raw transcript
- Q4 output: "Into `study_pack.json`, plus a Markdown file with questions first and answers later (Recommended)" - criteria RECALL-02, RECALL-04, RECALL-10
- Q5 shape: "Flashcards: prompt and answer. Quizzes: stem, at least 3 choices, one correct answer, and an explanation (Recommended)" - criteria RECALL-05, RECALL-06
- Q6 timestamps: "Required on every card and quiz item, equal to a topic start in the study pack, with a youtu.be link in Markdown (Recommended)" - criteria RECALL-07, RECALL-10; Must never N3
- Q7 coverage: "At least one flashcard and one quiz item per topic (Recommended)" - criterion RECALL-09
- Q8 language: "The same language as the study pack (Recommended)" - criterion RECALL-08; Out of Scope translation
- Q9 existing recall: "Refuse and exit 1 unless `--force` is passed, same as notes (Recommended)" - criteria RECALL-16, RECALL-17
- Q10 `notes --force`: "Replace the notes and drop the recall items, and print a warning to regenerate them (Recommended)" - criterion RECALL-22
- Q11 invalid AI output: "Retry once with the validation error, then exit 1 and write nothing (Recommended)" - criteria RECALL-12, RECALL-13
- Q12 must never: "Exit 0 or write recall output that failed validation (Recommended)" - Must never N1, criteria RECALL-12, RECALL-13
- Q12 must never: "A quiz item with fewer than 3 choices, duplicate choices, or a correct index out of range (Recommended)" - Must never N2, criterion RECALL-06
- Q12 must never: "A timestamp that matches no topic start in the study pack (Recommended)" - Must never N3, criterion RECALL-07
- Q12 must never: "Change or delete `transcript.json`, `metadata.json`, or `notes.md` (Recommended)" - Must never N4, criterion RECALL-19
- Q12 must never: "Silently drop a card or question that failed validation (Recommended)" - Must never N5, criteria RECALL-12, RECALL-13
- Q13 Markdown filename: "`./output/<video_id>/recall.md`, with questions first and answers later (Recommended)" - criteria RECALL-02, RECALL-10
- Q14 success stdout: "`./output/<video_id>/recall.md` (Recommended)" - criterion RECALL-03
- Q15 missing study pack: "Exit 1, print `No study notes found for video <video_id>; run youtube-notes notes <url> first`, and make no model request (Recommended)" - criterion RECALL-14
- Q16 invalid study pack: "Exit 1, print `Study notes for video <video_id> are invalid; run youtube-notes notes <url> --force`, and make no model request (Recommended)" - criterion RECALL-15
- Q17 failed write: "Leave no new recall items and keep the previous pack and Markdown, as notes does (Recommended)" - criterion RECALL-18
- Q18 `ingest --force` with recall: "Keep the current warning `Warning: removed study notes for <video_id>; run youtube-notes notes <url> to regenerate` (Recommended)" - criterion RECALL-29
- Q19 model settings: "The same `YOUTUBE_NOTES_MODEL`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `./.env` rules as `notes` (Recommended)" - criteria RECALL-20, RECALL-21, RECALL-23, RECALL-26
- Q20 existing-recall detection: "When `study_pack.json` already has a non-empty `flashcards` or `quizzes` list, or `recall.md` exists (Recommended)" - criterion RECALL-16

## User Stories

### P1: Generate flashcards and quizzes from saved notes ⭐ MVP

**User Story**: As a student, I want flashcards and a quiz generated from a lecture I already turned into notes, so I can practise recall and jump back to the matching moment in the video.

**Why P1**: This is the first active-recall output the product can produce.

**Acceptance Criteria**:

1. **RECALL-01** WHEN the user runs `youtube-notes recall <url>` with a URL that ING-01 accepts THEN the system SHALL read `study_pack.json` from `./output/<video_id>/`
2. **RECALL-02** WHEN recall generation succeeds THEN the system SHALL write `study_pack.json` and `recall.md` under `./output/<video_id>/`
3. **RECALL-03** WHEN recall generation succeeds THEN the system SHALL print `./output/<video_id>/recall.md` to stdout and exit 0
4. **RECALL-04** WHEN recall generation succeeds THEN `study_pack.json` SHALL keep `video_id`, `title`, `source_url`, `language_code`, `summary`, `takeaways`, and `topics` unchanged from the pack that was read, and SHALL hold a non-empty `flashcards` list and a non-empty `quizzes` list
5. **RECALL-05** The system SHALL accept a flashcard only when it holds a non-empty `prompt`, a non-empty `answer`, and a `start`
6. **RECALL-06** The system SHALL accept a quiz item only when it holds a non-empty `stem`, at least three `choices` that are non-empty and unique after stripping whitespace, a `correct_index` that is an integer from 0 through one less than the number of choices, a non-empty `explanation`, and a `start`
7. **RECALL-07** The system SHALL accept a flashcard or quiz `start` only when it equals the `start` of a topic in the pack that was read
8. **RECALL-08** WHEN the system asks the model for recall items THEN the request SHALL instruct the model to write in the language whose code is the pack's `language_code`
9. **RECALL-09** WHEN recall generation succeeds THEN every topic in the pack SHALL have at least one flashcard whose `start` equals that topic's `start`, and at least one quiz item whose `start` equals that topic's `start`
10. **RECALL-10** WHEN recall generation succeeds THEN `recall.md` SHALL contain, in this order: `# <title>`, a link to `source_url`, `## Flashcards` with one numbered prompt per flashcard, `## Quiz` with one numbered stem per quiz item and its choices lettered from `A`, and `## Answers` with each flashcard's answer and each quiz item's correct letter, correct choice, and explanation; each flashcard prompt and quiz stem SHALL include `[<time>](https://youtu.be/<video_id>?t=<seconds>)`, where `<seconds>` is `start` rounded down and `<time>` is `m:ss` below one hour and `h:mm:ss` from one hour; the Flashcards and Quiz sections SHALL NOT include answers, correct letters, or explanations
11. **RECALL-11** WHEN recall generation succeeds THEN `flashcards` and `quizzes` in `study_pack.json` SHALL each be listed in ascending `start` order
12. **RECALL-12** IF a model reply is not JSON, fails the recall schema, breaks RECALL-06, RECALL-07, or RECALL-09, or ends with `finish_reason` `length` THEN the system SHALL send one retry request that includes the validation error
13. **RECALL-13** IF the retry reply also fails RECALL-12's checks THEN the system SHALL exit 1, print `The model returned invalid recall items for video <video_id>` to stderr, and write no new `study_pack.json` or `recall.md`
14. **RECALL-14** IF `./output/<video_id>/study_pack.json` does not exist THEN the system SHALL exit 1, print `No study notes found for video <video_id>; run youtube-notes notes <url> first` to stderr, where `<url>` is the URL the user passed, and make no model request
15. **RECALL-15** IF `study_pack.json` fails StudyPack validation or holds zero topics THEN the system SHALL exit 1, print `Study notes for video <video_id> are invalid; run youtube-notes notes <url> --force` to stderr, where `<url>` is the URL the user passed, and make no model request
16. **RECALL-16** IF `study_pack.json` already holds a non-empty `flashcards` or `quizzes` list, or `./output/<video_id>/recall.md` exists, and `--force` is absent THEN the system SHALL exit 1, print `Recall items already exist: ./output/<video_id>/recall.md (pass --force to overwrite)` to stderr, leave `study_pack.json` and `recall.md` unchanged, and make no model request
17. **RECALL-17** WHERE `--force` is present and recall items already exist THEN the system SHALL replace the `flashcards` and `quizzes` lists and `recall.md` with the new items
18. **RECALL-18** IF the run fails after it starts writing THEN the system SHALL leave no new recall items in `study_pack.json` and no new `recall.md`, and SHALL leave any previous pack and `recall.md` unchanged
19. **RECALL-19** The system SHALL leave `transcript.json`, `metadata.json`, and `notes.md` byte-for-byte unchanged on every run
20. **RECALL-20** The system SHALL send requests to the OpenAI-compatible chat completions API at `OPENAI_BASE_URL` when set, otherwise the OpenAI default, with the key in `OPENAI_API_KEY` and the model in `YOUTUBE_NOTES_MODEL`
21. **RECALL-21** IF `YOUTUBE_NOTES_MODEL` is unset or empty THEN the system SHALL exit 1, print `Set YOUTUBE_NOTES_MODEL to the model name` to stderr, and make no model request
22. **RECALL-22** WHEN `youtube-notes notes <url> --force` replaces a pack that holds flashcards, quizzes, or `recall.md` THEN the system SHALL write the new pack with empty `flashcards` and `quizzes` lists, remove `recall.md` if it exists, print `Warning: removed recall items for <video_id>; run youtube-notes recall <url> to regenerate` to stderr, where `<url>` is the URL the user passed, and exit 0
23. **RECALL-23** IF `OPENAI_API_KEY` is unset or empty THEN the system SHALL exit 1, print `Set OPENAI_API_KEY (any value for local servers such as Ollama)` to stderr, and make no model request
24. **RECALL-24** IF the URL is not a supported YouTube video URL THEN the system SHALL exit 1, print `Invalid YouTube video URL` to stderr, and make no model request
25. **RECALL-25** IF the provider rejects the key, cannot be reached, times out, rate-limits after the SDK's retries, or returns any other API error THEN the system SHALL exit 1, print respectively `The model provider rejected the API key`, `Could not reach the model provider`, `The model provider timed out`, `The model provider rate-limited the request`, or `The model provider returned an error: <the provider's error message>` to stderr, where `<the provider's error message>` is the `message` field of the error object in the provider's response body (including a body that wraps that object in a list), else the body text, else the SDK's error text, and write no new recall items
26. **RECALL-26** WHERE a `.env` file exists in the current directory THEN the system SHALL read `YOUTUBE_NOTES_MODEL`, `OPENAI_API_KEY`, and `OPENAI_BASE_URL` from it for each variable that is unset or empty in the process environment, and SHALL use the process environment's value for each variable that is set and non-empty
27. **RECALL-27** WHERE the notes text exceeds the request limit THEN the system SHALL split the topics into consecutive batches that include every topic exactly once, generate recall items for each batch, and merge the items in batch order
28. **RECALL-28** IF recall generation for any batch fails after its retry THEN the system SHALL exit 1 and write no new `study_pack.json` or `recall.md`
29. **RECALL-29** WHEN `youtube-notes ingest <url> --force` replaces a `./output/<video_id>/` that holds flashcards, quizzes, or `recall.md` THEN the system SHALL remove them with the old directory, print `Warning: removed study notes for <video_id>; run youtube-notes notes <url> to regenerate` to stderr, where `<url>` is the URL the user passed, and exit 0

**Independent Test**: Seed `./output/<video_id>/` with a fixture study pack, run `youtube-notes recall <url>` with a fake model client, then confirm `study_pack.json` keeps the notes fields, every topic has a flashcard and a quiz item whose `start` matches that topic, and `recall.md` lists questions first and answers later with `youtu.be` links.

---

**Edge cases are criteria.** Missing configuration, missing or invalid stored notes, existing recall output, invalid model replies, batch failures, and provider errors are RECALL-12 through RECALL-16, RECALL-18, RECALL-21, and RECALL-23 through RECALL-28; regenerating notes over existing recall is RECALL-22; re-ingesting over existing recall is RECALL-29; where the model variables come from is RECALL-26.

## Implicit requirements sweep

| Dimension | Covered by |
| --- | --- |
| Input validation & bounds | RECALL-05, RECALL-06, RECALL-07, RECALL-15, RECALL-24 |
| Failure / partial-failure states | RECALL-13, RECALL-18, RECALL-25, RECALL-28 |
| Idempotency / retry / duplicates | RECALL-12 (one validation retry), RECALL-16, RECALL-17 |
| Auth boundaries & rate limits | RECALL-23, RECALL-25 |
| Concurrency / ordering | RECALL-11; concurrent runs on one video N/A because the existing per-video lock is reused in design |
| Data lifecycle / expiry | N/A because files stay until the user deletes them or passes `--force` |
| Observability | N/A because errors print one stderr line and nothing else is requested |
| External-dependency failure | RECALL-25 |
| State-transition integrity | RECALL-14, RECALL-16, RECALL-22, RECALL-29 |

## Sources

- Original project request, 2026-12-21 ([project roadmap chat](b8443b23-ed42-4097-a803-65fcc05f0f36)): flashcards as questions and answers for active recall; quizzes with multiple-choice options, correct answers, and explanations; preserve timestamps whenever possible
- Roadmap Phase 3: flashcard model with prompt, answer, optional timestamp; quiz model with stem, choices, correct index, explanation, optional timestamp; generate from notes; Markdown with answers separated from questions; at least three choices and exactly one correct answer
- Q1-Q20 answers above
- openai-python README, OpenAI chat completions reference, Ollama OpenAI compatibility docs
- Study-notes NOTE-14, NOTE-15, NOTE-16, NOTE-23, NOTE-26 for the shared provider configuration
