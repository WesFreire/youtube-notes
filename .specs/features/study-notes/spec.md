# Study Notes Specification

**Approved**: 2026-12-21 - user: "Spec re-approved with these changes"

## Problem Statement

A student can save a lecture's timestamped transcript, but a raw caption dump is not study material. This feature turns the saved transcript into topic notes, a summary, and key takeaways, written by an LLM, validated, and rendered as Markdown whose topics link back to the moment in the video.

## Goals

- [ ] Turn `./output/<video_id>/transcript.json` into a validated `study_pack.json` and a readable `notes.md`
- [ ] Every topic timestamp points at a real moment in the transcript
- [ ] Long lectures are covered end to end, or the run fails; never partial notes

## Out of Scope

| Feature | Reason |
| --- | --- |
| Flashcards and quizzes | Roadmap Phase 3 |
| PDF export | Roadmap Phase 4 |
| Running ingest automatically | Q3: notes reads the transcript ingest already saved |
| Timestamps on subtopics, definitions, examples, or takeaways | Q4: topics only |
| Anthropic, Gemini, or other non-OpenAI-compatible APIs | Q2: one OpenAI-compatible adapter |
| A `--notes-language` option or translation | Q5: notes follow the transcript language |
| Transcript cache, `--refresh`, config file | Roadmap Phase 5; a `.env` file for the three model variables is the one exception (Q15, NOTE-26) |
| Streaming output | Not requested |

---

## Must never

| # | Must never | Criterion |
| --- | --- | --- |
| N1 | Exit 0 or write `study_pack.json` from output that failed validation | NOTE-12, NOTE-13 |
| N2 | A topic timestamp that points outside the video or to no transcript snippet | NOTE-05 |
| N3 | Change or delete `transcript.json` or `metadata.json` | NOTE-22 |
| N4 | Silently skip part of a long lecture when a chunk fails | NOTE-10, NOTE-11 |

## External behavior

| Behavior relied on | Verified by | Evidence |
| --- | --- | --- |
| The `openai` Python SDK reads `OPENAI_API_KEY` and `OPENAI_BASE_URL` from the environment | doc | https://github.com/openai/openai-python README: `api_key=os.environ.get("OPENAI_API_KEY"), # This is the default and can be omitted`; "Or use the `OPENAI_BASE_URL` env var" |
| `POST /v1/chat/completions` returns `choices[].message.content` and `choices[].finish_reason`, where `length` means the token limit cut the output | doc | https://platform.openai.com/docs/api-reference/chat/create : finish_reason "will be stop if the model hit a natural stop point ... length if the maximum number of tokens specified in the request was reached" |
| The SDK raises `AuthenticationError` on 401, `RateLimitError` on 429, `BadRequestError` on 400, `APIConnectionError` on connection failure, and `APITimeoutError` on timeout | doc | openai-python README "Handling errors" table and "Timeouts": "On timeout, an `APITimeoutError` is thrown" |
| The SDK retries connection errors, 408, 409, 429, and 5xx twice by default before raising | doc | openai-python README "Retries": `max_retries` "default is 2" |
| The SDK times out a request after 10 minutes unless `timeout` is set | doc | openai-python README "Timeouts": "By default requests time out after 10 minutes" |
| Ollama serves `/v1/chat/completions` at `http://localhost:11434/v1/`; the API key is required by the client but ignored | doc | https://docs.ollama.com/api/openai-compatibility : `base_url='http://localhost:11434/v1/', api_key='ollama', # required but ignored` |
| Providers do not all support `response_format` JSON schema; the system cannot rely on it | doc | Ollama lists `response_format` as JSON mode only; OpenAI-compatible hosts vary. The spec validates the reply with Pydantic instead (NOTE-12) |

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --- | --- | --- | --- |

**Open questions:** none - all resolved or logged above.

## Answers

- Q1 scope: "Notes, summary, takeaways, study_pack.json and Markdown together, as in the roadmap (Recommended)" - criteria NOTE-02, NOTE-04, NOTE-07, NOTE-08; Out of Scope flashcards, quizzes, PDF
- Q2 provider: "Any OpenAI-compatible API, set by env vars for key, base URL and model; covers OpenAI, OpenRouter and local Ollama (Recommended)" - criteria NOTE-14, NOTE-15, NOTE-16, NOTE-23
- Q3 command: "Separate command `youtube-notes notes <url>` that reads the already-saved ./output/<video_id>/transcript.json and fails if ingest hasn't run (Recommended)" - criteria NOTE-01, NOTE-17, NOTE-18
- Q4 timestamps: "On topics only" - criteria NOTE-05, NOTE-08; Out of Scope subtopic timestamps
- Q5 notes language: "The same language as the transcript (Recommended)" - criterion NOTE-06
- Q6 invalid AI output: "Retry once with the validation error, then exit 1 and write nothing (Recommended)" - criteria NOTE-12, NOTE-13
- Q7 existing study pack: "Refuse and exit 1 unless --force is passed, same as ingest (Recommended)" - criteria NOTE-19, NOTE-20
- Q8 must never: "A timestamp that points outside the video or to no transcript snippet (Recommended)" - Must never N2, criterion NOTE-05
- Q8 must never: "Exit 0 or write study_pack.json from output that failed validation (Recommended)" - Must never N1, criteria NOTE-12, NOTE-13
- Q8 must never: "Change or delete transcript.json or metadata.json (Recommended)" - Must never N3, criterion NOTE-22
- Q8 must never: "Silently skip part of a long lecture when a chunk fails (Recommended)" - Must never N4, criteria NOTE-10, NOTE-11
- Q9 failed run after writing starts: "Yes, leave no new files and keep the old pair, as ingest does (Recommended)" - criterion NOTE-21
- Q10 model name: "Required; exit 1 with a message if unset (Recommended)" - criteria NOTE-14, NOTE-15
- Q11 success stdout: "./output/<video_id>/notes.md (Recommended)" - criterion NOTE-03
- Q12 `ingest --force` with existing notes: "Replace everything, notes included, and print `Warning: removed study notes for <video_id>; run youtube-notes notes <url> to regenerate` (Recommended)" - criterion NOTE-25
- Q13 zero-snippet transcript: "Yes, add it to NOTE-18 (Recommended)" - criterion NOTE-18
- Q14 other provider errors: "`The model provider returned an error: <the provider's message>` (Recommended)" - criterion NOTE-23
- Q15 `.env` precedence: "The shell wins; `.env` only fills in what is missing (Recommended)" - criterion NOTE-26
- Q15 `.env` location: "The current directory only, the same place `./output` goes (Recommended)" - criterion NOTE-26
- Q15 scope: "Yes: add NOTE-26 to the study-notes spec, with a test and its own commit (Recommended)" - criterion NOTE-26
- Q16 verifier notes (the literal `<url>` in two messages, the SDK's `Error code` text, and brackets in topic titles): "fix those 3" - criteria NOTE-17, NOTE-18, NOTE-23, NOTE-08

## User Stories

### P1: Generate study notes from a saved transcript ⭐ MVP

**User Story**: As a student, I want to turn a lecture I already ingested into organized notes with a summary and takeaways, so I can review it without rewatching the whole video.

**Why P1**: This is the first output a student can study from.

**Acceptance Criteria**:

1. **NOTE-01** WHEN the user runs `youtube-notes notes <url>` with a URL that ING-01 accepts THEN the system SHALL read `transcript.json` and `metadata.json` from `./output/<video_id>/`
2. **NOTE-02** WHEN note generation succeeds THEN the system SHALL write `study_pack.json` and `notes.md` under `./output/<video_id>/`
3. **NOTE-03** WHEN note generation succeeds THEN the system SHALL print `./output/<video_id>/notes.md` to stdout and exit 0
4. **NOTE-04** WHEN note generation succeeds THEN `study_pack.json` SHALL hold `video_id`, `title` and `source_url` copied from `metadata.json`, `language_code` copied from `transcript.json`, a non-empty `summary`, at least one `takeaways` string, and at least one topic; each topic SHALL hold `title`, `start`, `explanation`, `subtopics` (each with `title` and `explanation`), `definitions` (each with `term` and `definition`), `key_concepts`, and `examples`
5. **NOTE-05** The system SHALL accept a topic `start` only when it equals the `start` of a snippet in `transcript.json`
6. **NOTE-06** WHEN the system asks the model for notes THEN the request SHALL instruct the model to write in the language whose code is the transcript's `language_code`
7. **NOTE-07** WHEN note generation succeeds THEN `study_pack.json` SHALL list topics in ascending `start` order
8. **NOTE-08** WHEN note generation succeeds THEN `notes.md` SHALL contain, in this order: `# <title>`, a link to `source_url`, `## Summary` with the summary, `## Key Takeaways` with one bullet per takeaway, and one `## <topic title> [<time>](https://youtu.be/<video_id>?t=<seconds>)` section per topic with its explanation, subtopics, definitions, key concepts, and examples, where `\`, `[`, and `]` in `<topic title>` are each escaped with a backslash, `<seconds>` is `start` rounded down, and `<time>` is `m:ss` below one hour and `h:mm:ss` from one hour
9. **NOTE-09** WHERE the transcript text exceeds the chunk limit THEN the system SHALL split the snippets into consecutive chunks that include every snippet exactly once, generate topics for each chunk, and merge the topics in chunk order
10. **NOTE-10** IF note generation for any chunk fails after its retry THEN the system SHALL exit 1 and write no `study_pack.json` or `notes.md`
11. **NOTE-11** WHEN note generation succeeds on a chunked transcript THEN every chunk SHALL contribute at least one topic whose `start` lies within that chunk's snippets
12. **NOTE-12** IF a model reply is not JSON, fails the study pack schema, breaks NOTE-05, or ends with `finish_reason` `length` THEN the system SHALL send one retry request that includes the validation error
13. **NOTE-13** IF the retry reply also fails NOTE-12's checks THEN the system SHALL exit 1, print `The model returned invalid study notes for video <video_id>` to stderr, and write no `study_pack.json` or `notes.md`
14. **NOTE-14** The system SHALL send requests to the OpenAI-compatible chat completions API at `OPENAI_BASE_URL` when set, otherwise the OpenAI default, with the key in `OPENAI_API_KEY` and the model in `YOUTUBE_NOTES_MODEL`
15. **NOTE-15** IF `YOUTUBE_NOTES_MODEL` is unset or empty THEN the system SHALL exit 1, print `Set YOUTUBE_NOTES_MODEL to the model name` to stderr, and make no model request
16. **NOTE-16** IF `OPENAI_API_KEY` is unset or empty THEN the system SHALL exit 1, print `Set OPENAI_API_KEY (any value for local servers such as Ollama)` to stderr, and make no model request
17. **NOTE-17** IF `./output/<video_id>/transcript.json` does not exist THEN the system SHALL exit 1, print `No transcript found for video <video_id>; run youtube-notes ingest <url> first` to stderr, where `<url>` is the URL the user passed, and make no model request
18. **NOTE-18** IF `transcript.json` fails ING-22 validation, `transcript.json` holds zero snippets, or `metadata.json` is missing or invalid THEN the system SHALL exit 1, print `Stored files for video <video_id> are invalid; run youtube-notes ingest <url> --force` to stderr, where `<url>` is the URL the user passed, and make no model request
19. **NOTE-19** IF `./output/<video_id>/study_pack.json` exists and `--force` is absent THEN the system SHALL exit 1, print `Study notes already exist: ./output/<video_id>/study_pack.json (pass --force to overwrite)` to stderr, leave `study_pack.json` and `notes.md` unchanged, and make no model request
20. **NOTE-20** WHERE `--force` is present and `study_pack.json` exists THEN the system SHALL replace `study_pack.json` and `notes.md` with the new pack
21. **NOTE-21** IF the run fails after it starts writing THEN the system SHALL leave no new `study_pack.json` or `notes.md`, and SHALL leave any previous pair unchanged
22. **NOTE-22** The system SHALL leave `transcript.json` and `metadata.json` byte-for-byte unchanged on every run
23. **NOTE-23** IF the provider rejects the key, cannot be reached, times out, rate-limits after the SDK's retries, or returns any other API error THEN the system SHALL exit 1, print respectively `The model provider rejected the API key`, `Could not reach the model provider`, `The model provider timed out`, `The model provider rate-limited the request`, or `The model provider returned an error: <the provider's error message>` to stderr, where `<the provider's error message>` is the `message` field of the error object in the provider's response body (including a body that wraps that object in a list), else the body text, else the SDK's error text, and write no `study_pack.json` or `notes.md`
24. **NOTE-24** IF the URL is not a supported YouTube video URL THEN the system SHALL exit 1, print `Invalid YouTube video URL` to stderr, and make no model request
25. **NOTE-25** WHEN `youtube-notes ingest <url> --force` replaces a `./output/<video_id>/` that holds `study_pack.json` or `notes.md` THEN the system SHALL remove them with the old directory, print `Warning: removed study notes for <video_id>; run youtube-notes notes <url> to regenerate` to stderr, where `<url>` is the URL the user passed, and exit 0
26. **NOTE-26** WHERE a `.env` file exists in the current directory THEN the system SHALL read `YOUTUBE_NOTES_MODEL`, `OPENAI_API_KEY`, and `OPENAI_BASE_URL` from it for each variable that is unset or empty in the process environment, and SHALL use the process environment's value for each variable that is set and non-empty

**Independent Test**: Seed `./output/<video_id>/` with a fixture transcript and metadata, run `youtube-notes notes <url>` with a fake model client, then confirm `study_pack.json` validates, every topic `start` matches a snippet, and `notes.md` shows the summary, takeaways, and topic headings with `youtu.be` links.

---

**Edge cases are criteria.** Missing configuration, missing or invalid stored files, existing output, invalid model replies, chunk failures, and provider errors are NOTE-10 and NOTE-12 through NOTE-24; re-ingesting over existing notes is NOTE-25; where the model variables come from is NOTE-26.

## Implicit requirements sweep

| Dimension | Covered by |
| --- | --- |
| Input validation & bounds | NOTE-04, NOTE-05, NOTE-12, NOTE-24 |
| Failure / partial-failure states | NOTE-10, NOTE-13, NOTE-21, NOTE-23 |
| Idempotency / retry / duplicates | NOTE-12 (one validation retry), NOTE-19, NOTE-20 |
| Auth boundaries & rate limits | NOTE-16, NOTE-23 |
| Concurrency / ordering | NOTE-07, NOTE-09; concurrent runs on one video N/A because the ingest store's per-video lock pattern is reused in design |
| Data lifecycle / expiry | N/A because files stay until the user deletes them or passes `--force` |
| Observability | N/A because errors print one stderr line and nothing else is requested |
| External-dependency failure | NOTE-23 |
| State-transition integrity | NOTE-17, NOTE-19, NOTE-25 |

## Sources

- Original project request, 2026-12-21 ([project roadmap chat](b8443b23-ed42-4097-a803-65fcc05f0f36)): structured notes by topics and subtopics with explanations, definitions, key concepts and examples; summary; key takeaways; preserve timestamps; LLM provider; Pydantic; pytest; uv; Markdown export
- Roadmap Phase 2: chunk-and-merge, LLM port with a fake, OpenAI-compatible adapter from env vars, `study_pack.json`, Markdown with deep links
- Q1-Q14 answers above; Q12-Q14 came from the cold plan review (review.md R1, R3, R4)
- openai-python README, OpenAI chat completions reference, Ollama OpenAI compatibility docs
