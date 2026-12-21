# Transcript ingest verification

verified_sha: afd9edc003cd44bf173c68f731472d44fb3d8b37
**Verdict**: PASS
**Proofs**: `proofs.md` at afd9edc
**Verifier**: independent sub-agent (author != verifier)

## Findings

None - probed URL parsing (watch+list, youtu.be?t=, shorts?feature=, live, playlist-only, 12-char id, foreign host, scheme-less), default track selection (manual en over generated en and de; first track when no English), first ingest, re-run without --force, empty transcript with --force over existing output, --force with the publish rename failing (old dir restored, no tmp/bak left), --force success replace; and checked youtube-transcript-api error hierarchy against the error mapping (IpBlocked -> RequestBlocked, InvalidVideoId -> unavailable).

## Notes

- A scheme-less URL (`youtube.com/watch?v=dQw4w9WgXcQ`) is rejected as `Invalid YouTube video URL`; ING-01 says "a URL matching `youtube.com/watch?v=`", which a user may read as accepting a pasted URL without `https://`. Worth a user decision if it matters.
- `music.youtube.com` and other subdomains outside `youtube.com`, `www.`, `m.` are rejected.
- A `.lock-<video_id>` file stays in `./output/` after every run; a crash (SIGKILL) mid-write can leave `.tmp-*`/`.bak-*` siblings, never `./output/<video_id>/` itself.
- When oEmbed fails and the store write then fails, stderr shows the metadata warning before the error; exit is still 1.
- A fetched `video_id` that differs from the parsed one fails with the generic `Ingest failed` (N1 holds; the message is not fixed by the spec).
