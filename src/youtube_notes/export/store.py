import os
import shutil
from pathlib import Path

from youtube_notes.ingest.store import TranscriptStore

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

    def publish(self, video_id: str, pdf_bytes: bytes, pack_bytes: bytes) -> Path:
        target = self.output_root / video_id
        with self.transcripts.lock(video_id):
            current = target / "study_pack.json"
            if not current.is_file() or current.read_bytes() != pack_bytes:
                raise PackChanged(video_id)
            tmp = target / f".export-tmp-{os.getpid()}"
            try:
                tmp.mkdir()
                (tmp / PDF).write_bytes(pdf_bytes)
                (tmp / PDF).rename(target / PDF)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        return target / PDF
