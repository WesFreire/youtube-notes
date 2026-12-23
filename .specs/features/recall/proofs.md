# recall proofs

**HEAD**: f753f69
**Tree**: clean
**Shell**: /bin/bash -o pipefail
**Result**: 31 pass, 0 fail

| Check | Proof | Result |
| --- | --- | --- |
| RECALL-01 | `run all` | pass |
| RECALL-02 | `run all` | pass |
| RECALL-03 | `run all` | pass |
| RECALL-04 | `run all` | pass |
| RECALL-05 | `run all` | pass |
| RECALL-06 | `run all` | pass |
| RECALL-07 | `run all` | pass |
| RECALL-08 | `run all` | pass |
| RECALL-09 | `run all` | pass |
| RECALL-10 | `run all` | pass |
| RECALL-11 | `run all` | pass |
| RECALL-12 | `run all` | pass |
| RECALL-13 | `run all` | pass |
| RECALL-14 | `run all` | pass |
| RECALL-15 | `run all` | pass |
| RECALL-16 | `run all` | pass |
| RECALL-17 | `run all` | pass |
| RECALL-18 | `run all` | pass |
| RECALL-19 | `run all` | pass |
| RECALL-20 | `run all` | pass |
| RECALL-21 | `run all` | pass |
| RECALL-22 | `run all` | pass |
| RECALL-23 | `run all` | pass |
| RECALL-24 | `run all` | pass |
| RECALL-25 | `run all` | pass |
| RECALL-26 | `run all` | pass |
| RECALL-27 | `run all` | pass |
| RECALL-28 | `run all` | pass |
| RECALL-29 | `run all` | pass |
| Build | `uv sync` | pass |
| Build | `uv run pytest` | pass |

## Output

`Run all` - exit 0

```
tests/test_recall.py::test_invalid_url_fails_without_request[RECALL-24-https://www.youtube.com/playlist?list=PL1] PASSED [ 95%]
tests/test_recall.py::test_existing_recall_without_force_refuses_without_request[RECALL-16-True-True] PASSED [ 95%]
tests/test_recall.py::test_existing_recall_without_force_refuses_without_request[RECALL-16-True-False] PASSED [ 96%]
tests/test_recall.py::test_existing_recall_without_force_refuses_without_request[RECALL-16-False-True] PASSED [ 96%]
tests/test_recall.py::test_empty_recall_lists_do_not_count_as_existing[RECALL-16] PASSED [ 96%]
tests/test_recall.py::test_force_replaces_recall_lists_and_markdown[RECALL-17] PASSED [ 97%]
tests/test_recall.py::test_failure_while_publishing_keeps_previous_pack_and_recall[RECALL-18] PASSED [ 97%]
tests/test_recall.py::test_failure_while_publishing_leaves_no_new_recall[RECALL-18] PASSED [ 98%]
tests/test_recall.py::test_notes_force_drops_recall_and_warns[RECALL-22-True-True] PASSED [ 98%]
tests/test_recall.py::test_notes_force_drops_recall_and_warns[RECALL-22-True-False] PASSED [ 98%]
tests/test_recall.py::test_notes_force_drops_recall_and_warns[RECALL-22-False-True] PASSED [ 99%]
tests/test_recall.py::test_notes_force_without_recall_has_no_warning[RECALL-22] PASSED [ 99%]
tests/test_recall.py::test_notes_force_failure_restores_recall[RECALL-22] PASSED [100%]

============================= 255 passed in 0.72s ==============================
```
