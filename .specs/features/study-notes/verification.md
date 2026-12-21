# Study notes verification

verified_sha: 07ad866db2ab1d6fb405e4f703a7236e1eb3462b
**Verdict**: PASS
**Proofs**: `proofs.md` at 07ad866
**Verifier**: independent sub-agent (author != verifier)

## Findings

None - probed a missing transcript, a three-chunk lecture whose second chunk fails its retry (exit 1, no pack or notes, three requests), a three-chunk success (one topic per chunk at least, ascending starts), `--force` with the `notes.md` rename failing mid-publish (old pair byte-identical, no tmp or backup left), a summary reply that fails and then retries cut off by `length` (invalid-notes message), and `m:ss` / `h:mm:ss` at 59.99, 3599.5, 3600.0 and 3725.9.

## Notes

- NOTE-17 and NOTE-18 print the literal text `<url>` (`run youtube-notes ingest <url> first`), matching the spec's wording; NOTE-25 interpolates the user's URL. If the user expects their URL there too, it needs a decision.
- A failure that is not a model, settings or stored-file error (a publish error, a held lock, the transcript changing between read and publish) prints the generic `Note generation failed`; the spec fixes no message for these, and the probe showed nothing written.
- `The model provider returned an error: <message>` uses the SDK's `APIError.message`, which for status errors reads like `Error code: 500 - {...}` rather than only the provider's own text.
- Settings are read only after the stored files and the existing-pack check pass, so a run with both a missing transcript and no `YOUTUBE_NOTES_MODEL` reports the transcript first; no request is made in either order.
- The summary step asks the model again for each batch when topics exceed `SUMMARY_CHARS`; each of those calls gets its own retry, and any failure exits 1 with the invalid-notes message.
- Topic titles are not escaped in the Markdown heading; a title containing `]` or `[` could break the link text.
