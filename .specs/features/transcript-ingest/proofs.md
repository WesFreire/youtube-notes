# transcript-ingest proofs

**HEAD**: afd9edc
**Tree**: clean
**Shell**: /bin/bash -o pipefail
**Result**: 27 pass, 0 fail

| Check | Proof | Result |
| --- | --- | --- |
| ING-01 | `run all` | pass |
| ING-02 | `run all` | pass |
| ING-03 | `run all` | pass |
| ING-04 | `run all` | pass |
| ING-05 | `run all` | pass |
| ING-06 | `run all` | pass |
| ING-07 | `run all` | pass |
| ING-08 | `run all` | pass |
| ING-09 | `run all` | pass |
| ING-10 | `run all` | pass |
| ING-11 | `run all` | pass |
| ING-12 | `run all` | pass |
| ING-13 | `run all` | pass |
| ING-14 | `run all` | pass |
| ING-15 | `run all` | pass |
| ING-16 | `run all` | pass |
| ING-17 | `run all` | pass |
| ING-18 | `run all` | pass |
| ING-19 | `run all` | pass |
| ING-20 | `run all` | pass |
| ING-21 | `run all` | pass |
| ING-22 | `run all` | pass |
| ING-24 | `run all` | pass |
| ING-25 | `run all` | pass |
| ING-23 | `run all` | pass |
| Build | `uv sync` | pass |
| Build | `uv run pytest` | pass |

## Output

`Run all` - exit 0

```
tests/test_ingest.py::test_language_option_miss_fails_and_writes_nothing[ING-23] PASSED [ 85%]
tests/test_ingest.py::test_metadata_stores_title_and_channel_from_oembed[ING-09] PASSED [ 86%]
tests/test_ingest.py::test_metadata_stores_source_url_as_passed[ING-10-https://www.youtube.com/watch?v=dQw4w9WgXcQ] PASSED [ 87%]
tests/test_ingest.py::test_metadata_stores_source_url_as_passed[ING-10-https://youtu.be/dQw4w9WgXcQ?si=share123] PASSED [ 88%]
tests/test_ingest.py::test_metadata_failure_uses_video_id_and_warns[ING-25] PASSED [ 90%]
tests/test_ingest.py::test_failed_write_leaves_no_output_directory[ING-20-write] PASSED [ 91%]
tests/test_ingest.py::test_failed_write_leaves_no_output_directory[ING-20-validate] PASSED [ 92%]
tests/test_ingest.py::test_failed_write_leaves_no_output_directory[ING-20-rename] PASSED [ 93%]
tests/test_ingest.py::test_failed_force_write_restores_previous_output[ING-20] PASSED [ 95%]
tests/test_ingest.py::test_force_write_leaves_no_backup_after_success[ING-21] PASSED [ 96%]
tests/test_ingest.py::test_store_refuses_destination_created_before_publish[ING-12] PASSED [ 97%]
tests/test_ingest.py::test_concurrent_write_for_same_video_is_refused[ING-20] PASSED [ 98%]
tests/test_ingest.py::test_fetched_video_id_mismatch_writes_nothing[ING-04] PASSED [100%]

============================== 80 passed in 0.09s ==============================
```
