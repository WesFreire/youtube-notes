from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

SETTING_NAMES = ("YOUTUBE_NOTES_MODEL", "OPENAI_API_KEY", "OPENAI_BASE_URL")


class MissingSetting(Exception):
    pass


@dataclass
class LlmSettings:
    model: str
    api_key: str
    base_url: str | None


def with_dotenv(environ: Mapping[str, str], path: Path) -> dict[str, str]:
    merged = dict(environ)
    if not path.is_file():
        return merged
    values = dotenv_values(path)
    for name in SETTING_NAMES:
        value = values.get(name)
        if value is not None and not merged.get(name, "").strip():
            merged[name] = value
    return merged


def load_settings(environ: Mapping[str, str]) -> LlmSettings:
    model = environ.get("YOUTUBE_NOTES_MODEL", "").strip()
    if not model:
        raise MissingSetting("Set YOUTUBE_NOTES_MODEL to the model name")
    api_key = environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise MissingSetting(
            "Set OPENAI_API_KEY (any value for local servers such as Ollama)"
        )
    base_url = environ.get("OPENAI_BASE_URL", "").strip() or None
    return LlmSettings(model=model, api_key=api_key, base_url=base_url)
