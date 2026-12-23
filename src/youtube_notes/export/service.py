from dataclasses import dataclass

from youtube_notes.export.pdf import render_pdf
from youtube_notes.export.store import ExportStore
from youtube_notes.ingest.urls import parse_video_id
from youtube_notes.notes.models import StudyPack

EXPORT_FAILED = "PDF export failed"


@dataclass
class ExportResult:
    ok: bool
    output_path: str | None = None
    error_message: str | None = None


class ExportService:
    def __init__(self, store: ExportStore) -> None:
        self.store = store

    def run(self, url: str, force: bool) -> ExportResult:
        video_id = parse_video_id(url)
        try:
            return self._run(video_id, force)
        except Exception:
            return ExportResult(ok=False, error_message=EXPORT_FAILED)

    def _run(self, video_id: str, force: bool) -> ExportResult:
        path = self.store.pack_path(video_id)
        with self.store.transcripts.lock(video_id):
            pack_bytes = path.read_bytes()
            pack = StudyPack.model_validate_json(pack_bytes)
        self.store.publish(video_id, render_pdf(pack), pack_bytes)
        return ExportResult(ok=True, output_path=f"./output/{video_id}/study.pdf")
