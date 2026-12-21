import shutil
from pathlib import Path

from youtube_notes.ingest.models import MetadataDocument, TranscriptDocument


def load_transcript(path: Path) -> TranscriptDocument:
    return TranscriptDocument.model_validate_json(path.read_text())


def load_metadata(path: Path) -> MetadataDocument:
    return MetadataDocument.model_validate_json(path.read_text())


class TranscriptStore:
    def __init__(self, root: Path) -> None:
        self.root = root

    def path_for(self, video_id: str) -> Path:
        return self.root / video_id

    def exists(self, video_id: str) -> bool:
        return self.path_for(video_id).exists()

    def write(
        self, transcript: TranscriptDocument, metadata: MetadataDocument, force: bool
    ) -> Path:
        target = self.path_for(transcript.video_id)
        if force and target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True, exist_ok=True)
        (target / "transcript.json").write_text(transcript.model_dump_json(indent=2))
        (target / "metadata.json").write_text(metadata.model_dump_json(indent=2))
        load_transcript(target / "transcript.json")
        load_metadata(target / "metadata.json")
        return target
