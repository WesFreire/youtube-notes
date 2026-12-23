# reliability proofs

**HEAD**: 1273428
**Tree**: clean
**Shell**: /bin/bash -o pipefail
**Result**: 54 pass, 0 fail

| Check | Proof | Result |
| --- | --- | --- |
| C1 | `walk output/WRlfwBof66s after the last slice, or another lecture the user names` | pass (Walked) |
| REL-01 | `run all` | pass |
| REL-02 | `run all` | pass |
| REL-03 | `run all` | pass |
| REL-04 | `run all` | pass |
| REL-05 | `run all` | pass |
| REL-06 | `run all` | pass |
| REL-07 | `run all` | pass |
| REL-08 | `run all` | pass |
| REL-09 | `run all` | pass |
| REL-10 | `run all` | pass |
| REL-11 | `run all` | pass |
| REL-12 | `run all` | pass |
| REL-13 | `run all` | pass |
| REL-14 | `run all` | pass |
| REL-15 | `run all` | pass |
| REL-16 | `run all` | pass |
| REL-17 | `run all` | pass |
| REL-18 | `run all` | pass |
| REL-19 | `run all` | pass |
| REL-20 | `run all` | pass |
| REL-21 | `run all` | pass |
| REL-22 | `run all` | pass |
| REL-23 | `run all` | pass |
| REL-24 | `run all` | pass |
| REL-39 | `run all` | pass |
| REL-48 | `run all` | pass |
| REL-49 | `run all` | pass |
| REL-50 | `run all` | pass |
| REL-51 | `run all` | pass |
| REL-25 | `run all` | pass |
| REL-26 | `run all` | pass |
| REL-27 | `run all` | pass |
| REL-28 | `run all` | pass |
| REL-29 | `run all` | pass |
| REL-30 | `run all` | pass |
| REL-31 | `run all` | pass |
| REL-40 | `run all` | pass |
| REL-32 | `run all` | pass |
| REL-33 | `run all` | pass |
| REL-34 | `run all` | pass |
| REL-35 | `run all` | pass |
| REL-41 | `run all` | pass |
| REL-42 | `run all` | pass |
| REL-43 | `run all` | pass |
| REL-44 | `run all` | pass |
| REL-45 | `run all` | pass |
| REL-46 | `run all` | pass |
| REL-47 | `run all` | pass |
| REL-36 | `run all` | pass |
| REL-37 | `run live` | pass |
| REL-38 | `run all` | pass |
| Build | `uv sync` | pass |
| Build | `uv run pytest` | pass |

## Output

`Run all` - exit 0

```
tests/test_recall.py::test_recall_force_drops_pdf_and_warns[REL-24] PASSED [ 96%]
tests/test_recall.py::test_recall_force_failure_restores_pdf[PDF-20] PASSED [ 97%]
tests/test_recall.py::test_recall_regenerates_when_recall_model_is_missing_or_different[REL-18-None] PASSED [ 97%]
tests/test_recall.py::test_recall_regenerates_when_recall_model_is_missing_or_different[REL-18-other-model] PASSED [ 97%]
tests/test_recall.py::test_recall_invalid_pack_exits_without_regenerating[REL-19-not json] PASSED [ 97%]
tests/test_recall.py::test_recall_invalid_pack_exits_without_regenerating[REL-19-{"topics": []}] PASSED [ 98%]
tests/test_recall.py::test_recall_force_regenerates_matching_items[REL-20] PASSED [ 98%]
tests/test_recall.py::test_recall_regenerates_partial_items[REL-49-flashcards0-quizzes0] PASSED [ 98%]
tests/test_recall.py::test_recall_regenerates_partial_items[REL-49-flashcards1-quizzes1] PASSED [ 98%]
tests/test_recall.py::test_recall_regenerates_partial_items[REL-49-flashcards2-quizzes2] PASSED [ 99%]
tests/test_recall.py::test_failed_recall_refresh_leaves_previous_items[REL-43] PASSED [ 99%]
tests/test_recall.py::test_recall_sends_no_extra_validation_retry[REL-44] PASSED [ 99%]
tests/test_recall.py::test_recall_miss_without_api_key_makes_no_request[REL-45] PASSED [100%]

======================== 395 passed, 1 skipped in 7.92s ========================
```

`Run live` - exit 0

```
============================= test session starts ==============================
platform darwin -- Python 3.13.18, pytest-9.2.0, pluggy-1.7.0 -- /Users/wes/Documents/projects/youtube-notes/.venv/bin/python
cachedir: .pytest_cache
rootdir: /Users/wes/Documents/projects/youtube-notes
configfile: pyproject.toml
plugins: anyio-4.16.0
collecting ... collected 396 items / 395 deselected / 1 selected

tests/test_live.py::test_live_ingest_writes_timestamped_transcript[REL-37] PASSED [100%]

====================== 1 passed, 395 deselected in 2.58s =======================
```
