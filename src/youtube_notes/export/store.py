import os
import shutil
from pathlib import Path

from youtube_notes.ingest.store import OutputExists, TranscriptStore

PDF = "study.pdf"


class PackChanged(Exception):
    pass


class ExportStore:
    def __init__(self, output_root: Path, transcripts: TranscriptStore) -> None:
        self.output_root = output_root
        self.transcripts = transcripts

    def pack_path(self, video_id: str) -> Path:
        return self.output_root / video_id / "study_pack.json"

    def pdf_path(self, video_id: str) -> Path:
        return self.output_root / video_id / PDF

    def pdf_exists(self, video_id: str) -> bool:
        return self.pdf_path(video_id).exists()

    def publish(
        self, video_id: str, pdf_bytes: bytes, force: bool, pack_bytes: bytes
    ) -> Path:
        target = self.output_root / video_id
        final = target / PDF
        with self.transcripts.lock(video_id):
            current = target / "study_pack.json"
            if not current.is_file() or current.read_bytes() != pack_bytes:
                raise PackChanged(video_id)
            if final.exists() and not force:
                raise OutputExists(final)
            tmp = target / f".export-tmp-{os.getpid()}"
            backup = target / f".export-bak-{os.getpid()}"
            moved = False
            try:
                tmp.mkdir()
                (tmp / PDF).write_bytes(pdf_bytes)
                if final.exists():
                    backup.mkdir()
                    final.rename(backup / PDF)
                    moved = True
                (tmp / PDF).rename(final)
            except BaseException:
                if moved:
                    final.unlink(missing_ok=True)
                    (backup / PDF).rename(final)
                raise
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
                shutil.rmtree(backup, ignore_errors=True)
        return final
