# study-notes proofs

**HEAD**: 7188bd9
**Tree**: clean
**Shell**: /bin/bash -o pipefail
**Result**: 28 pass, 0 fail

| Check | Proof | Result |
| --- | --- | --- |
| NOTE-01 | `run all` | pass |
| NOTE-02 | `run all` | pass |
| NOTE-03 | `run all` | pass |
| NOTE-04 | `run all` | pass |
| NOTE-05 | `run all` | pass |
| NOTE-06 | `run all` | pass |
| NOTE-07 | `run all` | pass |
| NOTE-08 | `run all` | pass |
| NOTE-09 | `run all` | pass |
| NOTE-10 | `run all` | pass |
| NOTE-11 | `run all` | pass |
| NOTE-12 | `run all` | pass |
| NOTE-13 | `run all` | pass |
| NOTE-14 | `run all` | pass |
| NOTE-15 | `run all` | pass |
| NOTE-16 | `run all` | pass |
| NOTE-17 | `run all` | pass |
| NOTE-18 | `run all` | pass |
| NOTE-19 | `run all` | pass |
| NOTE-20 | `run all` | pass |
| NOTE-21 | `run all` | pass |
| NOTE-22 | `run all` | pass |
| NOTE-23 | `run all` | pass |
| NOTE-24 | `run all` | pass |
| NOTE-25 | `run all` | pass |
| NOTE-26 | `run all` | pass |
| Build | `uv sync` | pass |
| Build | `uv run pytest` | pass |

## Output

`Run all` - exit 0

```
tests/test_notes.py::test_ingest_files_stay_byte_for_byte_unchanged[NOTE-22-invalid] PASSED [ 92%]
tests/test_notes.py::test_ingest_files_stay_byte_for_byte_unchanged[NOTE-22-provider] PASSED [ 93%]
tests/test_notes.py::test_existing_pack_without_force_is_refused_without_request[NOTE-19] PASSED [ 93%]
tests/test_notes.py::test_force_replaces_existing_pack_and_notes[NOTE-20] PASSED [ 94%]
tests/test_notes.py::test_failure_while_publishing_keeps_previous_pair[NOTE-21] PASSED [ 95%]
tests/test_notes.py::test_failure_while_publishing_leaves_no_new_files[NOTE-21] PASSED [ 95%]
tests/test_notes.py::test_transcript_replaced_mid_run_publishes_nothing[NOTE-21] PASSED [ 96%]
tests/test_notes.py::test_dotenv_fills_variables_missing_from_the_environment[NOTE-26] PASSED [ 96%]
tests/test_notes.py::test_environment_wins_over_dotenv_when_set_and_non_empty[NOTE-26] PASSED [ 97%]
tests/test_notes.py::test_dotenv_replaces_an_empty_environment_value[NOTE-26-] PASSED [ 98%]
tests/test_notes.py::test_dotenv_replaces_an_empty_environment_value[NOTE-26-   ] PASSED [ 98%]
tests/test_notes.py::test_missing_dotenv_leaves_the_environment_unchanged[NOTE-26] PASSED [ 99%]
tests/test_notes.py::test_dotenv_ignores_variables_other_than_the_three_settings[NOTE-26] PASSED [100%]

============================= 162 passed in 0.39s ==============================
```
