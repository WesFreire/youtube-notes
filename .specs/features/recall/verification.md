# Recall verification

verified_sha: d5539be91ecba3e45286f3d7fafc7d9a84180d62
**Verdict**: PASS
**Proofs**: `proofs.md` at 2a208af
**Verifier**: independent sub-agent (author != verifier)

## Findings

None - probed QuizItem `correct_index` with `True`, `"1"` and `1.0` (all coerced to the in-range integer 1, so the stored item still satisfies RECALL-06; recorded as a note).

## Notes

- RECALL-06 / N2: `QuizItem.correct_index` uses Pydantic lax mode, so a reply with `"1"`, `1.0` or `true` is accepted and stored as `1`. The stored data is a valid in-range integer, but the reply is not literally an integer; `StrictInt` would reject it and trigger the RECALL-12 retry.
- Choice uniqueness is case-sensitive (`"Paris"` and `"paris"` are both accepted); the spec only asks for uniqueness after stripping whitespace, so this matches.
- `notes --force` decides whether to warn (RECALL-22) by parsing the old pack; an unparseable old pack with no `recall.md` gets no warning, which is consistent since there are no readable recall items to drop.
- Read-only review of RECALL-16/17/18 (refusal before any model request, re-check under the lock, backup-and-restore publish of both files), RECALL-19 (only `study_pack.json` and `recall.md` are written), RECALL-27/28 (consecutive batches, merged result re-checked against every topic) and RECALL-29 (`recall.md` counted in the ingest warning) found nothing worth probing.
