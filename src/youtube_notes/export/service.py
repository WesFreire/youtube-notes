from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader

from youtube_notes.export.pdf import render_pdf
from youtube_notes.export.store import ExportStore
from youtube_notes.ingest.store import OutputExists
from youtube_notes.ingest.urls import InvalidVideoUrl, parse_video_id
from youtube_notes.notes.models import StudyPack

EXPORT_FAILED = "PDF export failed"


class NoStudyPack(Exception):
    pass


class InvalidStudyPack(Exception):
    pass


class NoRecallItems(Exception):
    pass


@dataclass
class ExportResult:
    ok: bool
    output_path: str | None = None
    error_message: str | None = None


class ExportService:
    def __init__(self, store: ExportStore, output_label: str = "./output") -> None:
        self.store = store
        self.output_label = output_label

    def run(self, url: str, force: bool) -> ExportResult:
        try:
            video_id = parse_video_id(url)
        except InvalidVideoUrl:
            return ExportResult(ok=False, error_message="Invalid YouTube video URL")
        try:
            return self._run(video_id, force)
        except NoStudyPack:
            message = (
                f"No study notes found for video {video_id}; "
                f"run youtube-notes notes {url} first"
            )
        except InvalidStudyPack:
            message = (
                f"Study notes for video {video_id} are invalid; "
                f"run youtube-notes notes {url} --force"
            )
        except NoRecallItems:
            message = (
                f"No recall items found for video {video_id}; "
                f"run youtube-notes recall {url} first"
            )
        except OutputExists:
            message = (
                f"PDF already exists: {self.output_label}/{video_id}/study.pdf "
                "(pass --force to overwrite)"
            )
        except Exception:
            message = EXPORT_FAILED
        return ExportResult(ok=False, error_message=message)

    def _run(self, video_id: str, force: bool) -> ExportResult:
        if self.store.pdf_exists(video_id) and not force:
            return ExportResult(
                ok=True, output_path=f"{self.output_label}/{video_id}/study.pdf"
            )
        pack, pack_bytes = self._read(video_id)
        if not pack.flashcards or not pack.quizzes:
            raise NoRecallItems()
        pdf_bytes = render_pdf(pack)
        if not _readable(pdf_bytes, pack.title):
            return ExportResult(ok=False, error_message=EXPORT_FAILED)
        self.store.publish(video_id, pdf_bytes, force, pack_bytes)
        return ExportResult(
            ok=True, output_path=f"{self.output_label}/{video_id}/study.pdf"
        )

    def _read(self, video_id: str) -> tuple[StudyPack, bytes]:
        path = self.store.pack_path(video_id)
        if not path.is_file():
            raise NoStudyPack()
        with self.store.transcripts.lock(video_id):
            if not path.is_file():
                raise NoStudyPack()
            try:
                pack_bytes = path.read_bytes()
                pack = StudyPack.model_validate_json(pack_bytes)
            except (OSError, ValueError) as error:
                raise InvalidStudyPack() from error
        return pack, pack_bytes


def _readable(pdf_bytes: bytes, title: str) -> bool:
    if not pdf_bytes.startswith(b"%PDF"):
        return False
    reader = PdfReader(BytesIO(pdf_bytes))
    if len(reader.pages) < 1:
        return False
    text = " ".join(page.extract_text() for page in reader.pages)
    return " ".join(title.split()) in " ".join(text.split())
