from typing import Protocol

from youtube_notes.ingest.models import CaptionTrack, FetchedCaptions, Snippet


class CaptionError(Exception):
    pass


class NoTranscript(CaptionError):
    pass


class VideoUnavailable(CaptionError):
    pass


class RequestBlocked(CaptionError):
    pass


class CaptionClient(Protocol):
    def list_tracks(self, video_id: str) -> list[CaptionTrack]: ...

    def fetch_track(
        self, video_id: str, language_code: str, is_generated: bool
    ) -> FetchedCaptions: ...


def _map_library_errors(func):
    def wrapper(*args, **kwargs):
        import youtube_transcript_api as yta

        try:
            return func(*args, **kwargs)
        except yta.NoTranscriptFound as e:
            raise NoTranscript() from e
        except yta.RequestBlocked as e:
            raise RequestBlocked() from e
        except (yta.VideoUnavailable, yta.InvalidVideoId) as e:
            raise VideoUnavailable() from e

    return wrapper


class YoutubeCaptionClient:
    def __init__(self, api=None) -> None:
        if api is None:
            from youtube_transcript_api import YouTubeTranscriptApi

            api = YouTubeTranscriptApi()
        self._api = api

    @_map_library_errors
    def list_tracks(self, video_id: str) -> list[CaptionTrack]:
        return [
            CaptionTrack(
                language=t.language,
                language_code=t.language_code,
                is_generated=t.is_generated,
            )
            for t in self._api.list(video_id)
        ]

    @_map_library_errors
    def fetch_track(
        self, video_id: str, language_code: str, is_generated: bool
    ) -> FetchedCaptions:
        transcript = next(
            (
                t
                for t in self._api.list(video_id)
                if t.language_code == language_code and t.is_generated == is_generated
            ),
            None,
        )
        if transcript is None:
            raise NoTranscript()
        fetched = transcript.fetch()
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
