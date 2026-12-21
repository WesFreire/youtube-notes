from typing import Protocol

from youtube_notes.ingest.models import CaptionTrack, FetchedCaptions, Snippet


class CaptionClient(Protocol):
    def list_tracks(self, video_id: str) -> list[CaptionTrack]: ...

    def fetch_track(
        self, video_id: str, language_code: str, is_generated: bool
    ) -> FetchedCaptions: ...


class YoutubeCaptionClient:
    def __init__(self) -> None:
        from youtube_transcript_api import YouTubeTranscriptApi

        self._api = YouTubeTranscriptApi()

    def _find(self, video_id: str, language_code: str, is_generated: bool):
        for transcript in self._api.list(video_id):
            if (
                transcript.language_code == language_code
                and transcript.is_generated == is_generated
            ):
                return transcript
        raise LookupError(f"{video_id}:{language_code}")

    def list_tracks(self, video_id: str) -> list[CaptionTrack]:
        return [
            CaptionTrack(
                language=t.language,
                language_code=t.language_code,
                is_generated=t.is_generated,
            )
            for t in self._api.list(video_id)
        ]

    def fetch_track(
        self, video_id: str, language_code: str, is_generated: bool
    ) -> FetchedCaptions:
        fetched = self._find(video_id, language_code, is_generated).fetch()
        return FetchedCaptions(
            video_id=fetched.video_id,
            language=fetched.language,
            language_code=fetched.language_code,
            is_generated=fetched.is_generated,
            snippets=[
                Snippet(text=s.text, start=s.start, duration=s.duration)
                for s in fetched.snippets
            ],
        )
