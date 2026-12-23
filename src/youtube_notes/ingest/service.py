from dataclasses import dataclass, field

from youtube_notes.ingest.captions import (
    AgeRestricted,
    CaptionClient,
    NoTranscript,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
)
from youtube_notes.ingest.metadata import MetadataClient
from youtube_notes.ingest.models import (
    CaptionTrack,
    MetadataDocument,
    TranscriptDocument,
    VideoMetadata,
)
from youtube_notes.ingest.store import (
    OutputExists,
    TranscriptStore,
    load_metadata,
    load_transcript,
)
from youtube_notes.ingest.urls import InvalidVideoUrl, parse_video_id

INGEST_FAILED = "Ingest failed"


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
    warnings: list[str] = field(default_factory=list)
    error_message: str | None = None


def _failure(message: str) -> IngestResult:
    return IngestResult(ok=False, error_message=message)


def _caption_error_message(
    error: Exception, video_id: str, language: str | None
) -> str:
    if isinstance(error, LanguageNotFound):
        return f"No transcript available for language {language} on video {video_id}"
    if isinstance(error, NoTranscript):
        return f"No transcript available for video {video_id}"
    if isinstance(error, RequestBlocked):
        return "YouTube blocked the transcript request from this network"
    if isinstance(error, VideoUnavailable):
        return f"Video {video_id} is unavailable"
    if isinstance(error, TranscriptsDisabled):
        return f"Transcripts are disabled for video {video_id}"
    if isinstance(error, AgeRestricted):
        return f"Video {video_id} is age-restricted and transcripts cannot be fetched"
    return INGEST_FAILED


class IngestService:
    def __init__(
        self,
        captions: CaptionClient,
        metadata: MetadataClient,
        store: TranscriptStore,
        output_label: str = "./output",
    ) -> None:
        self.captions = captions
        self.metadata = metadata
        self.store = store
        self.output_label = output_label

    def _cached_transcript(
        self, video_id: str, language: str | None
    ) -> TranscriptDocument | None:
        directory = self.store.path_for(video_id)
        transcript_path = directory / "transcript.json"
        metadata_path = directory / "metadata.json"
        if not transcript_path.is_file() or not metadata_path.is_file():
            return None
        try:
            with self.store.lock(video_id):
                transcript = load_transcript(transcript_path)
                load_metadata(metadata_path)
        except (OSError, ValueError):
            return None
        if language is not None and language != transcript.language_code:
            return None
        return transcript

    def _cache_invalid(self, video_id: str) -> bool:
        directory = self.store.path_for(video_id)
        transcript_path = directory / "transcript.json"
        metadata_path = directory / "metadata.json"
        if not transcript_path.is_file() or not metadata_path.is_file():
            return True
        try:
            load_transcript(transcript_path)
            load_metadata(metadata_path)
        except (OSError, ValueError):
            return True
        return False

    def run(self, url: str, language: str | None, force: bool) -> IngestResult:
        try:
            video_id = parse_video_id(url)
        except InvalidVideoUrl:
            return _failure("Invalid YouTube video URL")
        exists_message = (
            f"Output already exists: {self.output_label}/{video_id} "
            "(pass --force to overwrite)"
        )
        replace = force
        if not force and self.store.exists(video_id):
            cached = self._cached_transcript(video_id, language)
            if cached is not None:
                warnings = []
                if cached.is_generated:
                    warnings.append(
                        f"Warning: captions for {video_id} are auto-generated"
                    )
                return IngestResult(
                    ok=True,
                    output_dir=f"{self.output_label}/{video_id}",
                    warnings=warnings,
                )
            if self._cache_invalid(video_id):
                return _failure(
                    f"Stored files for video {video_id} are invalid; "
                    f"run youtube-notes ingest {url} --refresh"
                )
            replace = True
        force = replace

        try:
            track = select_track(self.captions.list_tracks(video_id), language)
            fetched = self.captions.fetch_track(
                video_id, track.language_code, track.is_generated
            )
        except Exception as error:
            return _failure(_caption_error_message(error, video_id, language))
        if not fetched.snippets:
            return _failure(f"No transcript available for video {video_id}")
        if fetched.video_id != video_id:
            return _failure(INGEST_FAILED)

        meta = self.metadata.fetch(video_id)
        warnings = []
        if fetched.is_generated:
            warnings.append(f"Warning: captions for {video_id} are auto-generated")
        if meta is None:
            meta = VideoMetadata(title=video_id, channel=video_id)
            warnings.append(f"Warning: could not fetch video metadata for {video_id}")
        transcript = TranscriptDocument(**fetched.model_dump())
        metadata = MetadataDocument(
            video_id=video_id,
            source_url=url,
            title=meta.title,
            channel=meta.channel,
        )
        try:
            written = self.store.write(transcript, metadata, force)
        except OutputExists:
            return _failure(exists_message)
        except Exception:
            return _failure(INGEST_FAILED)
        if written.removed_notes:
            warnings.append(
                f"Warning: removed study notes for {video_id}; "
                f"run youtube-notes notes {url} to regenerate"
            )
        return IngestResult(
            ok=True, output_dir=f"{self.output_label}/{video_id}", warnings=warnings
        )
