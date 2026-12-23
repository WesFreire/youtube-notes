from pathlib import Path
from typing import Annotated, Callable

import typer

from youtube_notes.export.service import ExportService
from youtube_notes.export.store import ExportStore
from youtube_notes.ingest.service import IngestService
from youtube_notes.ingest.store import TranscriptStore
from youtube_notes.notes.service import NotesService
from youtube_notes.notes.store import NotesStore
from youtube_notes.recall.service import RecallService
from youtube_notes.recall.store import RecallStore


def _default_service() -> IngestService:
    import os

    from youtube_notes.config import load_app_config
    from youtube_notes.ingest.captions import YoutubeCaptionClient
    from youtube_notes.ingest.metadata import YoutubeOEmbedClient

    config = load_app_config(Path.cwd(), os.environ)
    return IngestService(
        captions=YoutubeCaptionClient(),
        metadata=YoutubeOEmbedClient(),
        store=TranscriptStore(config.output_root),
        output_label=config.output_label,
    )


service_factory: Callable[[], IngestService] = _default_service


def _default_llm():
    import os

    from youtube_notes.config import load_app_config
    from youtube_notes.notes.llm import OpenAICompatibleClient
    from youtube_notes.notes.settings import LlmSettings, MissingSetting, with_dotenv

    config = load_app_config(Path.cwd(), os.environ)
    if not config.model:
        raise MissingSetting("Set YOUTUBE_NOTES_MODEL to the model name")
    if not config.api_key:
        raise MissingSetting(
            "Set OPENAI_API_KEY (any value for local servers such as Ollama)"
        )
    environ = with_dotenv(os.environ, Path.cwd() / ".env")
    base_url = environ.get("OPENAI_BASE_URL", "").strip() or None
    return OpenAICompatibleClient(
        LlmSettings(model=config.model, api_key=config.api_key, base_url=base_url)
    )


def _default_notes_service() -> NotesService:
    import os

    from youtube_notes.config import load_app_config

    config = load_app_config(Path.cwd(), os.environ)
    root = config.output_root
    return NotesService(
        llm_factory=_default_llm,
        store=NotesStore(root, TranscriptStore(root)),
        model=config.model,
        api_key=config.api_key,
        output_label=config.output_label,
    )


notes_service_factory: Callable[[], NotesService] = _default_notes_service


def _default_recall_service() -> RecallService:
    import os

    from youtube_notes.config import load_app_config

    config = load_app_config(Path.cwd(), os.environ)
    root = config.output_root
    return RecallService(
        llm_factory=_default_llm,
        store=RecallStore(root, TranscriptStore(root)),
        model=config.model,
        api_key=config.api_key,
        output_label=config.output_label,
    )


recall_service_factory: Callable[[], RecallService] = _default_recall_service


def _default_export_service() -> ExportService:
    import os

    from youtube_notes.config import load_app_config

    config = load_app_config(Path.cwd(), os.environ)
    root = config.output_root
    return ExportService(
        store=ExportStore(root, TranscriptStore(root)),
        output_label=config.output_label,
    )


def _require_config() -> None:
    import os

    from youtube_notes.config import InvalidConfig, load_app_config

    try:
        load_app_config(Path.cwd(), os.environ)
    except InvalidConfig as error:
        typer.echo(error.message, err=True)
        raise typer.Exit(1)


export_service_factory: Callable[[], ExportService] = _default_export_service

app = typer.Typer(no_args_is_help=True)


@app.callback()
def _root() -> None:
    """Turn YouTube lectures into study materials."""


@app.command()
def ingest(
    url: str,
    language: Annotated[str | None, typer.Option("--language")] = None,
    force: Annotated[bool, typer.Option("--force")] = False,
    refresh: Annotated[bool, typer.Option("--refresh")] = False,
) -> None:
    """Save a video's captions to ./output/<video_id>."""
    _require_config()
    if language is None:
        import os

        from youtube_notes.config import load_app_config

        language = load_app_config(Path.cwd(), os.environ).language
    result = service_factory().run(url, language, force or refresh)
    for warning in result.warnings:
        typer.echo(warning, err=True)
    if not result.ok:
        typer.echo(result.error_message, err=True)
        raise typer.Exit(1)
    typer.echo(result.output_dir)


@app.command()
def notes(
    url: str,
    force: Annotated[bool, typer.Option("--force")] = False,
    refresh: Annotated[bool, typer.Option("--refresh")] = False,
) -> None:
    """Write study notes for a saved transcript to ./output/<video_id>."""
    _require_config()
    result = notes_service_factory().run(url, force or refresh)
    if not result.ok:
        typer.echo(result.error_message, err=True)
        raise typer.Exit(1)
    for warning in result.warnings:
        typer.echo(warning, err=True)
    typer.echo(result.output_path)


@app.command()
def recall(
    url: str,
    force: Annotated[bool, typer.Option("--force")] = False,
    refresh: Annotated[bool, typer.Option("--refresh")] = False,
) -> None:
    """Write flashcards and quizzes for saved study notes to ./output/<video_id>."""
    _require_config()
    result = recall_service_factory().run(url, force or refresh)
    if not result.ok:
        typer.echo(result.error_message, err=True)
        raise typer.Exit(1)
    for warning in result.warnings:
        typer.echo(warning, err=True)
    typer.echo(result.output_path)


@app.command()
def export(
    url: str,
    force: Annotated[bool, typer.Option("--force")] = False,
    refresh: Annotated[bool, typer.Option("--refresh")] = False,
) -> None:
    """Write a printable PDF of saved study notes to ./output/<video_id>."""
    _require_config()
    result = export_service_factory().run(url, force or refresh)
    if not result.ok:
        typer.echo(result.error_message, err=True)
        raise typer.Exit(1)
    typer.echo(result.output_path)


def main() -> None:
    app()
