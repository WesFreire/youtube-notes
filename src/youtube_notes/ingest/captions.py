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


class TranscriptsDisabled(CaptionError):
    pass


class AgeRestricted(CaptionError):
    pass


class CaptionTimeout(CaptionError):
    pass


class CaptionConnection(CaptionError):
    pass


CAPTION_TIMEOUT_SECONDS = 30
CAPTION_ATTEMPTS = 3


def _timeout_session():
    import requests

    class TimeoutSession(requests.Session):
        def request(self, *args, **kwargs):
            kwargs.setdefault("timeout", CAPTION_TIMEOUT_SECONDS)
            return super().request(*args, **kwargs)

    return TimeoutSession()


class CaptionClient(Protocol):
    def list_tracks(self, video_id: str) -> list[CaptionTrack]: ...

    def fetch_track(
        self, video_id: str, language_code: str, is_generated: bool
    ) -> FetchedCaptions: ...


def _map_library_errors(func):
    def wrapper(*args, **kwargs):
        import requests
        import youtube_transcript_api as yta

        try:
            return func(*args, **kwargs)
        except requests.Timeout as e:
            raise CaptionTimeout() from e
        except requests.ConnectionError as e:
            raise CaptionConnection() from e
        except yta.TranscriptsDisabled as e:
            raise TranscriptsDisabled() from e
        except yta.AgeRestricted as e:
            raise AgeRestricted() from e
        except yta.NoTranscriptFound as e:
            raise NoTranscript() from e
        except yta.RequestBlocked as e:
            raise RequestBlocked() from e
        except (yta.VideoUnavailable, yta.InvalidVideoId) as e:
            raise VideoUnavailable() from e

    return wrapper


def _retry_transient(func):
    def wrapper(*args, **kwargs):
        last: Exception | None = None
        for _ in range(CAPTION_ATTEMPTS):
            try:
                return func(*args, **kwargs)
            except (CaptionTimeout, CaptionConnection) as error:
                last = error
        raise last

    return wrapper


class YoutubeCaptionClient:
    def __init__(self, api=None) -> None:
        if api is None:
            from youtube_transcript_api import YouTubeTranscriptApi

            api = YouTubeTranscriptApi(http_client=_timeout_session())
        self._api = api

    @_retry_transient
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

    @_retry_transient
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
