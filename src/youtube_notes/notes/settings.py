from collections.abc import Mapping
from dataclasses import dataclass


class MissingSetting(Exception):
    pass


@dataclass
class LlmSettings:
    model: str
    api_key: str
    base_url: str | None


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
