from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from youtube_notes.notes.settings import with_dotenv


class InvalidConfig(Exception):
    def __init__(self) -> None:
        super().__init__("Invalid config: youtube-notes.toml")
        self.message = "Invalid config: youtube-notes.toml"


@dataclass
class AppConfig:
    output_root: Path
    output_label: str
    language: str | None
    model: str | None
    api_key: str | None


def load_app_config(cwd: Path, environ: Mapping[str, str]) -> AppConfig:
    merged = with_dotenv(environ, cwd / ".env")
    model = merged.get("YOUTUBE_NOTES_MODEL", "").strip() or None
    api_key = merged.get("OPENAI_API_KEY", "").strip() or None
    return AppConfig(
        output_root=cwd / "output",
        output_label="./output",
        language=None,
        model=model,
        api_key=api_key,
    )
