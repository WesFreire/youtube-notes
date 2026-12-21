from pathlib import Path

from youtube_notes.ingest.models import MetadataDocument, TranscriptDocument


class TranscriptStore:
    def __init__(self, root: Path) -> None:
        self.root = root

    def path_for(self, video_id: str) -> Path:
        return self.root / video_id

    def write(
        self, transcript: TranscriptDocument, metadata: MetadataDocument, force: bool
    ) -> Path:
        target = self.path_for(transcript.video_id)
        target.mkdir(parents=True, exist_ok=True)
        (target / "transcript.json").write_text(transcript.model_dump_json(indent=2))
        (target / "metadata.json").write_text(metadata.model_dump_json(indent=2))
        return target
