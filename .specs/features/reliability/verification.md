# Reliability verification

verified_sha: 1273428dea3d7e8e3ec5b80718c1e502691d97c6
**Verdict**: PASS
**Proofs**: `proofs.md` at 1273428dea3d7e8e3ec5b80718c1e502691d97c6
**Verifier**: independent sub-agent (author != verifier)

## Findings

None - no suspected Major required a probe; Must-never rows N1–N5 match the cache, config, restore, and warning paths at HEAD

## Notes

- REL-33's tests retry `list_tracks` only; `fetch_track` uses the same three-attempt wrapper.
- REL-35's test covers a blocked list; age-restricted, missing, disabled, unavailable, and invalid URL stay outside the retry catch.
- REL-50 and REL-51 are proved on notes; recall checks the model before a hit and skips the API key check on a hit.
- REL-07's tests cover a missing file and invalid transcript JSON; invalid `metadata.json` is rejected by `load_metadata` on the same path.
- REL-30's CLI test uses `api_key`; parse errors, unknown keys, and non-string values are covered in `test_config.py`.
- REL-36 skips live tests when `YOUTUBE_NOTES_LIVE` is unset; with that variable set, default `pytest` runs the live test because the skip follows the env var rather than marker selection alone.
- REL-40 is proved on ingest stdout; notes, recall, and export format paths from `output_label`.
- REL-34's ingest test raises `CaptionTimeout` on a fake client that does not retry; adapter tests count three list attempts.
- Notes still print NOTE-18's `--force` wording for invalid stored files; ingest invalid-cache messages use `--refresh`.
- Export still prints PDF-10's `--force` wording for an invalid pack.
- Command help still names `./output`.
