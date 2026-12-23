# PDF Export verification

verified_sha: 391ef5b13bcbfabe75cbd84dcbec1737ffaabd93
fix_pass_sha: 142b1267e05954d270f14c1f2681d69ea7ef8513
**Verdict**: FAIL
**Proofs**: `proofs.md` at 821f8fa
**Verifier**: independent sub-agent (author != verifier)

## Findings

| Finding | Probe | Fix | Closed |
| --- | --- | --- | --- |
| A valid pack whose title has CJK characters or emoji cannot be exported: DejaVu Sans has no glyphs for them, fpdf2 drops them, the readability check cannot find the title, and export exits 1 with `PDF export failed` (PDF-22, PDF-05) | valid pack with flashcards and quizzes, title `量子力学 入門 講義`: ok=False, `PDF export failed`; title `Intro to AI 🤖 lecture`: same. Titles `Plain lecture` and `Лекция по физике` export fine | bundle a fallback font that covers CJK (for example Noto Sans CJK) and emoji or symbols, and register it with `pdf.set_fallback_fonts`; or compare the title only on the characters the font can draw. Add a test with a CJK title and an emoji title | 142b126 (user: "cjk_and_emoji" - Noto Sans SC, Noto Sans KR and Noto Emoji registered as fallback fonts; tests PDF-22 CJK/kana/Hangul/emoji titles and PDF-06 CJK/emoji fields) |

## Notes

- The same missing-glyph problem affects body text (summary, topics, cards). Those characters disappear without an error, because the readability check looks only at the title. PDF-06 asks for every field "as stored", so the fix above should cover body text too.
- Probe of the normal path: a topic at 3725.9s rendered as `1:02:05` with `?t=3725`, the flashcard at 61s as `1:01`, and no answer, correct letter or explanation showed up before `Answers`. PDF-07 and PDF-08 behaved.
- PDF-10's zero-topics case is enforced by `StudyPack.topics` `min_length=1`, so it is reported as invalid.
- If `study_pack.json` changes between the read and the write (`PackChanged`), export reports the generic `PDF export failed` and writes nothing. The spec sets no message for this case.
- `StudyPack.title` is a plain `str`, so an empty title passes the readability check (an empty string is in any text). The spec does not cover this.
