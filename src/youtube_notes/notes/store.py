import os
import shutil
from pathlib import Path

from youtube_notes.ingest.store import OutputExists, TranscriptStore
from youtube_notes.notes.models import StudyPack

NAMES = ("study_pack.json", "notes.md")


class TranscriptChanged(Exception):
    pass


class NotesStore:
    def __init__(self, output_root: Path, transcripts: TranscriptStore) -> None:
        self.output_root = output_root
        self.transcripts = transcripts

    def pack_exists(self, video_id: str) -> bool:
        return (self.output_root / video_id / "study_pack.json").exists()

    def publish(
        self, pack: StudyPack, markdown: str, force: bool, transcript_bytes: bytes
    ) -> Path:
        target = self.output_root / pack.video_id
        with self.transcripts.lock(pack.video_id):
            transcript = target / "transcript.json"
            if not transcript.is_file() or transcript.read_bytes() != transcript_bytes:
                raise TranscriptChanged(pack.video_id)
            if self.pack_exists(pack.video_id) and not force:
                raise OutputExists(pack.video_id)
            tmp = target / f".notes-tmp-{os.getpid()}"
            backup = target / f".notes-bak-{os.getpid()}"
            placed: list[str] = []
            backed_up: list[str] = []
            try:
                tmp.mkdir()
                (tmp / "study_pack.json").write_text(pack.model_dump_json(indent=2))
                (tmp / "notes.md").write_text(markdown)
                StudyPack.model_validate_json((tmp / "study_pack.json").read_text())
                for name in NAMES:
                    if (target / name).exists():
                        backup.mkdir(exist_ok=True)
                        (target / name).rename(backup / name)
                        backed_up.append(name)
                for name in NAMES:
                    (tmp / name).rename(target / name)
                    placed.append(name)
            except BaseException:
                for name in placed:
                    (target / name).unlink(missing_ok=True)
                for name in backed_up:
                    (backup / name).rename(target / name)
                shutil.rmtree(tmp, ignore_errors=True)
                shutil.rmtree(backup, ignore_errors=True)
                raise
            shutil.rmtree(tmp, ignore_errors=True)
            shutil.rmtree(backup, ignore_errors=True)
        return target / "notes.md"
