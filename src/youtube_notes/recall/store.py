import os
import shutil
from pathlib import Path

from youtube_notes.ingest.store import OutputExists, TranscriptStore
from youtube_notes.notes.models import StudyPack

NAMES = ("study_pack.json", "recall.md")
STUDY_PDF = "study.pdf"


class PackChanged(Exception):
    pass


class RecallStore:
    def __init__(self, output_root: Path, transcripts: TranscriptStore) -> None:
        self.output_root = output_root
        self.transcripts = transcripts

    def pack_path(self, video_id: str) -> Path:
        return self.output_root / video_id / "study_pack.json"

    def write_markdown(self, video_id: str, markdown: str) -> None:
        target = self.output_root / video_id
        with self.transcripts.lock(video_id):
            (target / "recall.md").write_text(markdown)

    def recall_exists(self, video_id: str) -> bool:
        if (self.output_root / video_id / "recall.md").exists():
            return True
        try:
            pack = StudyPack.model_validate_json(self.pack_path(video_id).read_text())
        except (OSError, ValueError):
            return False
        return bool(pack.flashcards or pack.quizzes)

    def publish(
        self, pack: StudyPack, markdown: str, force: bool, pack_bytes: bytes
    ) -> bool:
        target = self.output_root / pack.video_id
        with self.transcripts.lock(pack.video_id):
            current = target / "study_pack.json"
            if not current.is_file() or current.read_bytes() != pack_bytes:
                raise PackChanged(pack.video_id)
            if self.recall_exists(pack.video_id) and not force:
                raise OutputExists(pack.video_id)
            dropped_pdf = (target / STUDY_PDF).exists()
            tmp = target / f".recall-tmp-{os.getpid()}"
            backup = target / f".recall-bak-{os.getpid()}"
            placed: list[str] = []
            backed_up: list[str] = []
            try:
                tmp.mkdir()
                (tmp / "study_pack.json").write_text(pack.model_dump_json(indent=2))
                (tmp / "recall.md").write_text(markdown)
                StudyPack.model_validate_json((tmp / "study_pack.json").read_text())
                for name in (*NAMES, STUDY_PDF):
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
        return dropped_pdf
