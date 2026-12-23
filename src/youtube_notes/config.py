import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from youtube_notes.notes.settings import with_dotenv

CONFIG_KEYS = ("model", "output_dir", "language")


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


def _toml_values(cwd: Path) -> dict[str, str]:
    path = cwd / "youtube-notes.toml"
    if not path.is_file():
        return {}
    with path.open("rb") as handle:
        data = tomllib.load(handle)
    values = {}
    for key in CONFIG_KEYS:
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            values[key] = value.strip()
    return values


def load_app_config(cwd: Path, environ: Mapping[str, str]) -> AppConfig:
    merged = with_dotenv(environ, cwd / ".env")
    toml = _toml_values(cwd)
    model = merged.get("YOUTUBE_NOTES_MODEL", "").strip() or toml.get("model")
    api_key = merged.get("OPENAI_API_KEY", "").strip() or None
    return AppConfig(
        output_root=cwd / "output",
        output_label="./output",
        language=toml.get("language"),
        model=model,
        api_key=api_key,
    )
