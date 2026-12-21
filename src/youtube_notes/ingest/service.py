from dataclasses import dataclass

from youtube_notes.ingest.captions import CaptionClient
from youtube_notes.ingest.metadata import MetadataClient
from youtube_notes.ingest.models import MetadataDocument, TranscriptDocument
from youtube_notes.ingest.store import TranscriptStore
from youtube_notes.ingest.urls import parse_video_id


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
        video_id = parse_video_id(url)
        track = self.captions.list_tracks(video_id)[0]
        fetched = self.captions.fetch_track(
            video_id, track.language_code, track.is_generated
        )
        if fetched.video_id != video_id:
            return IngestResult(ok=False, error_message="Ingest failed")
        meta = self.metadata.fetch(video_id)
        transcript = TranscriptDocument(**fetched.model_dump())
        metadata = MetadataDocument(
            video_id=video_id,
            source_url=url,
            title=meta.title,
            channel=meta.channel,
        )
        self.store.write(transcript, metadata, force)
        return IngestResult(ok=True, output_dir=f"./output/{video_id}")
