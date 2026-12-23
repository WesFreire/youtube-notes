# pdf-export proofs

**HEAD**: 821f8fa
**Tree**: clean
**Shell**: /bin/bash -o pipefail
**Result**: 24 pass, 0 fail

| Check | Proof | Result |
| --- | --- | --- |
| PDF-01 | `run all` | pass |
| PDF-02 | `run all` | pass |
| PDF-03 | `run all` | pass |
| PDF-04 | `run all` | pass |
| PDF-05 | `run all` | pass |
| PDF-06 | `run all` | pass |
| PDF-07 | `run all` | pass |
| PDF-08 | `run all` | pass |
| PDF-09 | `run all` | pass |
| PDF-10 | `run all` | pass |
| PDF-11 | `run all` | pass |
| PDF-12 | `run all` | pass |
| PDF-13 | `run all` | pass |
| PDF-14 | `run all` | pass |
| PDF-15 | `run all` | pass |
| PDF-16 | `run all` | pass |
| PDF-17 | `run all` | pass |
| PDF-18 | `run all` | pass |
| PDF-19 | `run all` | pass |
| PDF-20 | `run all` | pass |
| PDF-21 | `run all` | pass |
| PDF-22 | `run all` | pass |
| Build | `uv sync` | pass |
| Build | `uv run pytest` | pass |

## Output

`Run all` - exit 0

```
tests/test_recall.py::test_existing_recall_without_force_refuses_without_request[RECALL-16-False-True] PASSED [ 96%]
tests/test_recall.py::test_empty_recall_lists_do_not_count_as_existing[RECALL-16] PASSED [ 96%]
tests/test_recall.py::test_force_replaces_recall_lists_and_markdown[RECALL-17] PASSED [ 96%]
tests/test_recall.py::test_failure_while_publishing_keeps_previous_pack_and_recall[RECALL-18] PASSED [ 97%]
tests/test_recall.py::test_failure_while_publishing_leaves_no_new_recall[RECALL-18] PASSED [ 97%]
tests/test_recall.py::test_notes_force_drops_recall_and_warns[RECALL-22-True-True] PASSED [ 97%]
tests/test_recall.py::test_notes_force_drops_recall_and_warns[RECALL-22-True-False] PASSED [ 98%]
tests/test_recall.py::test_notes_force_drops_recall_and_warns[RECALL-22-False-True] PASSED [ 98%]
tests/test_recall.py::test_notes_force_without_recall_has_no_warning[RECALL-22] PASSED [ 98%]
tests/test_recall.py::test_notes_force_failure_restores_recall[RECALL-22] PASSED [ 99%]
tests/test_recall.py::test_recall_force_removes_pdf_and_warns[PDF-20] PASSED [ 99%]
tests/test_recall.py::test_recall_force_without_pdf_has_no_warning[PDF-20] PASSED [ 99%]
tests/test_recall.py::test_recall_force_failure_restores_pdf[PDF-20] PASSED [100%]

============================= 309 passed in 1.44s ==============================
```
