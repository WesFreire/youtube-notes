from dataclasses import dataclass

from youtube_notes.ingest.captions import (
    CaptionClient,
    NoTranscript,
    RequestBlocked,
    VideoUnavailable,
)
from youtube_notes.ingest.metadata import MetadataClient
from youtube_notes.ingest.models import (
    CaptionTrack,
    MetadataDocument,
    TranscriptDocument,
    VideoMetadata,
)
from youtube_notes.ingest.store import TranscriptStore
from youtube_notes.ingest.urls import InvalidVideoUrl, parse_video_id


class LanguageNotFound(LookupError):
    pass


def select_track(tracks: list[CaptionTrack], language: str | None) -> CaptionTrack:
    codes = [t.language_code for t in tracks]
    if not codes and language is None:
        raise NoTranscript()
    if language is not None:
        if language not in codes:
            raise LanguageNotFound(language)
        code = language
    elif "en" in codes:
        code = "en"
    else:
        code = next((c for c in codes if c.startswith("en-")), codes[0])
    candidates = [t for t in tracks if t.language_code == code]
    return next((t for t in candidates if not t.is_generated), candidates[0])


@dataclass
class IngestResult:
    ok: bool
    output_dir: str | None = None
    warning: str | None = None
    error_message: str | None = None


class IngestService:
    def __init__(
        self,
        captions: CaptionClient,
        metadata: MetadataClient,
        store: TranscriptStore,
    ) -> None:
        self.captions = captions
        self.metadata = metadata
        self.store = store

    def run(self, url: str, language: str | None, force: bool) -> IngestResult:
        try:
            video_id = parse_video_id(url)
        except InvalidVideoUrl:
            return IngestResult(ok=False, error_message="Invalid YouTube video URL")
        if self.store.exists(video_id) and not force:
            return IngestResult(
                ok=False,
                error_message=(
                    f"Output already exists: ./output/{video_id} "
                    "(pass --force to overwrite)"
                ),
            )
        no_transcript = f"No transcript available for video {video_id}"
        try:
            track = select_track(self.captions.list_tracks(video_id), language)
            fetched = self.captions.fetch_track(
                video_id, track.language_code, track.is_generated
            )
        except LanguageNotFound:
            return IngestResult(
                ok=False,
                error_message=(
                    f"No transcript available for language {language} "
                    f"on video {video_id}"
                ),
            )
        except NoTranscript:
            return IngestResult(ok=False, error_message=no_transcript)
        except RequestBlocked:
            return IngestResult(
                ok=False,
                error_message="YouTube blocked the transcript request from this network",
            )
        except VideoUnavailable:
            return IngestResult(
                ok=False, error_message=f"Video {video_id} is unavailable"
            )
        if not fetched.snippets:
            return IngestResult(ok=False, error_message=no_transcript)
        if fetched.video_id != video_id:
            return IngestResult(ok=False, error_message="Ingest failed")
        meta = self.metadata.fetch(video_id)
        warning = None
        if meta is None:
            meta = VideoMetadata(title=video_id, channel=video_id)
            warning = f"Warning: could not fetch video metadata for {video_id}"
        transcript = TranscriptDocument(**fetched.model_dump())
        metadata = MetadataDocument(
            video_id=video_id,
            source_url=url,
            title=meta.title,
            channel=meta.channel,
        )
        self.store.write(transcript, metadata, force)
        return IngestResult(
            ok=True, output_dir=f"./output/{video_id}", warning=warning
        )
