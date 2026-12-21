# Transcript Ingest Specification

**Approved**: 2026-12-21 - user: "spec approved."

## Problem Statement

A student cannot generate study materials from a YouTube lecture until the application can turn that video URL into a complete, timestamped transcript on disk. Caption fetch is the first external dependency and the source of every later timestamp.

## Goals

- [ ] Accept one YouTube video URL and persist its captions with start and duration on every snippet
- [ ] Fail closed on bad URLs, missing captions, blocked requests, and incomplete writes
- [ ] Leave a directory a later feature can read without calling YouTube again

## Out of Scope

| Feature | Reason |
| --- | --- |
| LLM study notes, summary, takeaways | Later feature, after ingest works |
| Flashcards and quizzes | Later feature |
| Markdown and PDF export | Later feature |
| Playlist or channel ingest | User chose a single video URL for this feature |
| Bare 11-character video ids as CLI input | Original request is a YouTube URL |
| Proxy configuration and cookie login | Local CLI first; cookie login is currently unsupported by youtube-transcript-api |
| Translation of captions | Not requested |
| Web UI, database, authentication | Original request keeps a local CLI |

---

## Must never

| # | Must never | Criterion |
| --- | --- | --- |
| N1 | Save captions under the wrong video id | ING-04 |
| N2 | Exit 0 with an empty or missing transcript | ING-03, ING-19 |
| N3 | Drop start/duration from stored snippets | ING-05 |
| N4 | Leave a half-written output directory after a failed fetch | ING-20 |

## External behavior

| Behavior relied on | Verified by | Evidence |
| --- | --- | --- |
| `YouTubeTranscriptApi().fetch(video_id)` returns snippets with `text`, `start`, and `duration`, plus `video_id`, `language`, `language_code`, and `is_generated` | sandbox | 2026-12-21: fetch `dQw4w9WgXcQ` returned 61 snippets; first snippet start `1.36`, duration `1.68`; raw keys `text`, `start`, `duration`; language `en`; `is_generated` false |
| `fetch` without `languages` defaults to English | doc | https://pypi.org/project/youtube-transcript-api/ : "By default, this will try to access the English transcript" |
| `list(video_id)` reports available tracks, including generated flags | sandbox | 2026-12-21: `dQw4w9WgXcQ` listed `en` manual, `de-DE`, `ja`, `pt-BR`, `es-419`, and `en` generated |
| A missing requested language raises `NoTranscriptFound` | sandbox | 2026-12-21: `fetch("dQw4w9WgXcQ", languages=["zz"])` raised `NoTranscriptFound` |
| Passing a full URL as the video id raises `InvalidVideoId` | sandbox | 2026-12-21: `fetch("https://www.youtube.com/watch?v=dQw4w9WgXcQ")` raised `InvalidVideoId` |
| An unusable video id can raise `VideoUnavailable` | sandbox | 2026-12-21: `fetch("not-a-valid-id")` raised `VideoUnavailable` |
| Disabled captions raise `TranscriptsDisabled`; age-restricted videos raise `AgeRestricted`; blocked IPs raise `RequestBlocked` or `IpBlocked` | doc | https://github.com/jdepoix/youtube-transcript-api/blob/master/youtube_transcript_api/_errors.py |
| Cookie authentication for age-restricted videos is currently unavailable | doc | PyPI README 1.2.6: cookie authentication "is currently not available" |
| YouTube oEmbed `GET https://www.youtube.com/oembed?url=<video-url>&format=json` returns `title` and `author_name` with no API key | sandbox | 2026-12-21: `dQw4w9WgXcQ` returned HTTP 200, title `Rick Astley - Never Gonna Give You Up (Official Video) (4K Remaster)`, author_name `Rick Astley` |
| oEmbed for a missing video id returns an error status, not JSON metadata | sandbox | 2026-12-21: `watch?v=xxxxxxxxxxx` returned HTTP 400 |

## Assumptions & Open Questions

| Assumption / decision | Chosen default | Rationale | Confirmed? |
| --- | --- | --- | --- |

**Open questions:** none - all resolved or logged above.

## Answers

- Q1 first feature scope: "Transcript ingest only (Recommended)" - Out of Scope notes, flashcards, quizzes, Markdown, PDF
- Q2 CLI success output: "Write ./output/<video_id>/transcript.json and metadata.json, then print the directory path (Recommended)" - criteria ING-02, ING-03
- Q3 caption language: "Prefer English, then the first available track; --language overrides (Recommended)" - criteria ING-06, ING-07
- Q4 existing output: "Refuse and exit non-zero unless --force is passed (Recommended)" - criteria ING-12, ING-21
- Q5 must never: "Save captions under the wrong video id (Recommended)" - Must never N1, criterion ING-04
- Q5 must never: "Exit 0 with an empty or missing transcript (Recommended)" - Must never N2, criteria ING-03, ING-19
- Q5 must never: "Drop start/duration from stored snippets (Recommended)" - Must never N3, criterion ING-05
- Q5 must never: "Leave a half-written output directory after a failed fetch (Recommended)" - Must never N4, criterion ING-20
- Q6 `--language` miss: "Exit 1 and write nothing (Recommended)" - criterion ING-23
- Q7 playlist URLs: "Reject it as an invalid video URL (Recommended)" - criteria ING-13, ING-24
- Q8 oEmbed failure: "Save the transcript anyway, use the video id as title and channel, warn on stderr, exit 0 (Recommended)" - criterion ING-25
- Q9 CLI command: "youtube-notes ingest <url> (Recommended)" - criterion ING-01
- Q10 manual vs generated: "Prefer the manually created track (Recommended)" - criterion ING-11
- Q11 output root: "./output/<video_id>/ under the current working directory (Recommended)" - criterion ING-02
- Q12 failure exit code: "1 for every failure (Recommended)" - criteria ING-12, ING-13, ING-14, ING-15, ING-16, ING-17, ING-18, ING-19, ING-23, ING-24

## User Stories

### P1: Save a timestamped transcript ⭐ MVP

**User Story**: As a student, I want to give a YouTube video URL and get that video's captions saved with timestamps so later study materials can point back to the lecture.

**Why P1**: Without a stored transcript, no later feature can run.

**Acceptance Criteria**:

1. **ING-01** WHEN the user runs `youtube-notes ingest` with a URL matching `youtube.com/watch?v=`, `youtu.be/`, `youtube.com/shorts/`, `youtube.com/embed/`, or `youtube.com/live/` THEN the system SHALL extract the 11-character video id from that URL
2. **ING-02** WHEN ingest succeeds THEN the system SHALL write `transcript.json` and `metadata.json` under `./output/<video_id>/`
3. **ING-03** WHEN ingest succeeds THEN the system SHALL print `./output/<video_id>` to stdout and exit 0
4. **ING-04** WHEN ingest succeeds THEN the system SHALL store the extracted video id in both `transcript.json` and `metadata.json`, and that id SHALL match the directory name
5. **ING-05** WHEN ingest succeeds THEN the system SHALL store every caption snippet with `text`, `start`, and `duration`
6. **ING-06** WHEN ingest runs with no `--language` THEN the system SHALL select an English track if one exists, otherwise the first track returned by the caption listing
7. **ING-07** WHERE `--language CODE` is present THEN the system SHALL select a caption track whose language code equals `CODE`
8. **ING-08** WHEN ingest succeeds THEN the system SHALL store `language`, `language_code`, and `is_generated` on `transcript.json`
9. **ING-09** WHEN ingest succeeds and oEmbed returns metadata THEN the system SHALL store `title` from oEmbed `title` and `channel` from oEmbed `author_name` in `metadata.json`
10. **ING-10** WHEN ingest succeeds THEN the system SHALL store `source_url` as the URL the user passed
11. **ING-11** WHEN both a manually created track and a generated track exist for the selected language THEN the system SHALL store the manually created track
12. **ING-12** IF `./output/<video_id>/` already exists and `--force` is absent THEN the system SHALL exit 1, print `Output already exists: ./output/<video_id> (pass --force to overwrite)` to stderr, and leave the existing files unchanged
13. **ING-13** IF the URL is not a supported YouTube video URL THEN the system SHALL exit 1, print `Invalid YouTube video URL` to stderr, and write no output directory
14. **ING-14** IF captions cannot be retrieved because none exist for the selected language rule THEN the system SHALL exit 1, print `No transcript available for video <video_id>` to stderr, and write no success output directory
15. **ING-15** IF YouTube blocks the request THEN the system SHALL exit 1, print `YouTube blocked the transcript request from this network` to stderr, and write no success output directory
16. **ING-16** IF the video is unavailable THEN the system SHALL exit 1, print `Video <video_id> is unavailable` to stderr, and write no success output directory
17. **ING-17** IF transcripts are disabled for the video THEN the system SHALL exit 1, print `Transcripts are disabled for video <video_id>` to stderr, and write no success output directory
18. **ING-18** IF the video is age-restricted THEN the system SHALL exit 1, print `Video <video_id> is age-restricted and transcripts cannot be fetched` to stderr, and write no success output directory
19. **ING-19** IF the fetched transcript contains zero snippets THEN the system SHALL exit 1, print `No transcript available for video <video_id>` to stderr, and write no success output directory
20. **ING-20** IF ingest fails after writing has started THEN the system SHALL leave no `./output/<video_id>/` directory created by that run
21. **ING-21** WHERE `--force` is present and `./output/<video_id>/` already exists THEN the system SHALL replace that directory with the new transcript and metadata
22. **ING-22** The system SHALL reject stored transcript JSON that lacks `video_id`, `language_code`, `is_generated`, or a snippet field `text`, `start`, or `duration`
23. **ING-24** IF the URL is a YouTube playlist URL with no video id THEN the system SHALL exit 1, print `Invalid YouTube video URL` to stderr, and write no output directory
24. **ING-25** IF caption fetch succeeds and oEmbed fails THEN the system SHALL write the transcript, set `title` and `channel` in `metadata.json` to the video id, print `Warning: could not fetch video metadata for <video_id>` to stderr, and exit 0

**Independent Test**: Run ingest against a fixture URL with a fake caption client and a fake oEmbed client, then read `./output/<video_id>/transcript.json` and confirm snippets keep `start` and `duration`.

---

### P2: Language override failure

**User Story**: As a student, I want `--language` to mean that language so I do not silently study the wrong captions.

**Why P2**: The default language rule can ship first; the override still needs a defined miss path.

**Acceptance Criteria**:

1. **ING-23** IF `--language CODE` is present and no track exists for `CODE` THEN the system SHALL exit 1, print `No transcript available for language CODE on video <video_id>` to stderr, and write no success output directory

**Independent Test**: Fake a listing with only `en` tracks, run ingest with `--language de`, and confirm exit 1 and no output directory.

---

**Edge cases are criteria.** Invalid URLs, empty transcripts, blocked networks, existing output, and partial writes are ING-12 through ING-20.

## Sources

- User request, 2026-12-21: YouTube URL in, transcript extracted, timestamps preserved, Python CLI, `youtube-transcript-api`, Pydantic, pytest, `uv`, local files
- Q1-Q5 answers above
- youtube-transcript-api 1.2.6 PyPI README and `_errors.py`
- Sandbox calls on 2026-12-21 against `dQw4w9WgXcQ` and YouTube oEmbed
