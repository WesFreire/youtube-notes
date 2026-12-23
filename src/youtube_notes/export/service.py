from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader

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
        pdf_bytes = render_pdf(pack)
        if not _readable(pdf_bytes, pack.title):
            return ExportResult(ok=False, error_message=EXPORT_FAILED)
        self.store.publish(video_id, pdf_bytes, pack_bytes)
        return ExportResult(ok=True, output_path=f"./output/{video_id}/study.pdf")


def _readable(pdf_bytes: bytes, title: str) -> bool:
    if not pdf_bytes.startswith(b"%PDF"):
        return False
    reader = PdfReader(BytesIO(pdf_bytes))
    if len(reader.pages) < 1:
        return False
    text = " ".join(page.extract_text() for page in reader.pages)
    return " ".join(title.split()) in " ".join(text.split())
