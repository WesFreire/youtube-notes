from pathlib import Path

from youtube_notes.notes.models import StudyPack


class NotesStore:
    def __init__(self, output_root: Path) -> None:
        self.output_root = output_root

    def publish(self, pack: StudyPack, markdown: str) -> Path:
        target = self.output_root / pack.video_id
        (target / "study_pack.json").write_text(pack.model_dump_json(indent=2))
        (target / "notes.md").write_text(markdown)
        return target / "notes.md"
