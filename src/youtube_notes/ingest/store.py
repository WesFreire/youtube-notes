import fcntl
import os
import shutil
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from youtube_notes.ingest.models import MetadataDocument, TranscriptDocument


class OutputExists(Exception):
    pass


class StoreLocked(Exception):
    pass


@dataclass
class WriteResult:
    path: Path
    removed_notes: bool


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

    @contextmanager
    def lock(self, video_id: str):
        with open(self.root / f".lock-{video_id}", "w") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as e:
                raise StoreLocked(video_id) from e
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)

    def write(
        self, transcript: TranscriptDocument, metadata: MetadataDocument, force: bool
    ) -> WriteResult:
        video_id = transcript.video_id
        target = self.path_for(video_id)
        self.root.mkdir(parents=True, exist_ok=True)
        with self.lock(video_id):
            if target.exists() and not force:
                raise OutputExists(video_id)
            removed_notes = any(
                (target / name).exists()
                for name in ("study_pack.json", "notes.md", "recall.md", "study.pdf")
            )
            tmp = self.root / f".tmp-{video_id}-{os.getpid()}"
            backup = self.root / f".bak-{video_id}-{os.getpid()}"
            moved_old = False
            try:
                tmp.mkdir()
                (tmp / "transcript.json").write_text(transcript.model_dump_json(indent=2))
                (tmp / "metadata.json").write_text(metadata.model_dump_json(indent=2))
                load_transcript(tmp / "transcript.json")
                load_metadata(tmp / "metadata.json")
                if target.exists():
                    target.rename(backup)
                    moved_old = True
                tmp.rename(target)
            except BaseException:
                shutil.rmtree(tmp, ignore_errors=True)
                if moved_old:
                    shutil.rmtree(target, ignore_errors=True)
                    backup.rename(target)
                raise
            if moved_old:
                shutil.rmtree(backup, ignore_errors=True)
        return WriteResult(path=target, removed_notes=removed_notes)
