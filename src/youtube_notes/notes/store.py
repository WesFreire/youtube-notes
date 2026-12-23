import os
import shutil
from pathlib import Path

from youtube_notes.ingest.store import OutputExists, TranscriptStore
from youtube_notes.notes.models import StudyPack

NAMES = ("study_pack.json", "notes.md")
RECALL_MD = "recall.md"
STUDY_PDF = "study.pdf"


class TranscriptChanged(Exception):
    pass


class NotesStore:
    def __init__(self, output_root: Path, transcripts: TranscriptStore) -> None:
        self.output_root = output_root
        self.transcripts = transcripts

    def pack_exists(self, video_id: str) -> bool:
        return (self.output_root / video_id / "study_pack.json").exists()

    def write_markdown(self, video_id: str, markdown: str) -> None:
        target = self.output_root / video_id
        with self.transcripts.lock(video_id):
            (target / "notes.md").write_text(markdown)

    def _holds_recall(self, video_id: str) -> bool:
        target = self.output_root / video_id
        if (target / RECALL_MD).exists():
            return True
        try:
            old = StudyPack.model_validate_json((target / "study_pack.json").read_text())
        except (OSError, ValueError):
            return False
        return bool(old.flashcards or old.quizzes)

    def publish(
        self, pack: StudyPack, markdown: str, force: bool, transcript_bytes: bytes
    ) -> tuple[bool, bool]:
        target = self.output_root / pack.video_id
        with self.transcripts.lock(pack.video_id):
            transcript = target / "transcript.json"
            if not transcript.is_file() or transcript.read_bytes() != transcript_bytes:
                raise TranscriptChanged(pack.video_id)
            if self.pack_exists(pack.video_id) and not force:
                raise OutputExists(pack.video_id)
            dropped_recall = self._holds_recall(pack.video_id)
            dropped_pdf = (target / STUDY_PDF).exists()
            tmp = target / f".notes-tmp-{os.getpid()}"
            backup = target / f".notes-bak-{os.getpid()}"
            placed: list[str] = []
            backed_up: list[str] = []
            try:
                tmp.mkdir()
                (tmp / "study_pack.json").write_text(pack.model_dump_json(indent=2))
                (tmp / "notes.md").write_text(markdown)
                StudyPack.model_validate_json((tmp / "study_pack.json").read_text())
                for name in (*NAMES, RECALL_MD, STUDY_PDF):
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
        return dropped_recall, dropped_pdf
