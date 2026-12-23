from youtube_notes.ingest.models import (
    CaptionTrack,
    FetchedCaptions,
    Snippet,
    VideoMetadata,
)
from youtube_notes.notes.llm import LlmReply

DEFAULT_SNIPPETS = [
    Snippet(text="welcome to the lecture", start=1.36, duration=1.68),
    Snippet(text="today we cover graphs", start=3.04, duration=2.5),
]


class FakeCaptionClient:
    def __init__(
        self,
        tracks: list[CaptionTrack] | None = None,
        snippets: list[Snippet] | None = None,
        fetched_video_id: str | None = None,
        error: Exception | None = None,
    ) -> None:
        self.tracks = (
            tracks
            if tracks is not None
            else [CaptionTrack(language="English", language_code="en", is_generated=False)]
        )
        self.snippets = DEFAULT_SNIPPETS if snippets is None else snippets
        self.fetched_video_id = fetched_video_id
        self.error = error
        self.fetched: list[tuple[str, str, bool]] = []
        self.listed: list[str] = []

    def list_tracks(self, video_id: str) -> list[CaptionTrack]:
        self.listed.append(video_id)
        if self.error:
            raise self.error
        return self.tracks

    def fetch_track(
        self, video_id: str, language_code: str, is_generated: bool
    ) -> FetchedCaptions:
        self.fetched.append((video_id, language_code, is_generated))
        track = next(
            t
            for t in self.tracks
            if t.language_code == language_code and t.is_generated == is_generated
        )
        return FetchedCaptions(
            video_id=self.fetched_video_id or video_id,
            language=track.language,
            language_code=track.language_code,
            is_generated=track.is_generated,
            snippets=self.snippets,
        )


class FakeMetadataClient:
    def __init__(self, metadata: VideoMetadata | None = None, fail: bool = False) -> None:
        self.metadata = metadata or VideoMetadata(
            title="Intro to Graphs", channel="CS Lectures"
        )
        self.fail = fail
        self.fetched: list[str] = []

    def fetch(self, video_id: str) -> VideoMetadata | None:
        self.fetched.append(video_id)
        return None if self.fail else self.metadata


class FakeLlmClient:
    def __init__(self, replies: list[LlmReply | Exception]) -> None:
        self.replies = list(replies)
        self.requests: list[list[dict[str, str]]] = []

    def complete(self, messages: list[dict[str, str]]) -> LlmReply:
        self.requests.append(messages)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply
