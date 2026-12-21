from pathlib import Path
from typing import Annotated, Callable

import typer

from youtube_notes.ingest.service import IngestService
from youtube_notes.ingest.store import TranscriptStore
from youtube_notes.notes.service import NotesService
from youtube_notes.notes.store import NotesStore


def _default_service() -> IngestService:
    from youtube_notes.ingest.captions import YoutubeCaptionClient
    from youtube_notes.ingest.metadata import YoutubeOEmbedClient

    return IngestService(
        captions=YoutubeCaptionClient(),
        metadata=YoutubeOEmbedClient(),
        store=TranscriptStore(Path.cwd() / "output"),
    )


service_factory: Callable[[], IngestService] = _default_service


def _default_llm():
    import os

    from youtube_notes.notes.llm import OpenAICompatibleClient
    from youtube_notes.notes.settings import load_settings, with_dotenv

    environ = with_dotenv(os.environ, Path.cwd() / ".env")
    return OpenAICompatibleClient(load_settings(environ))


def _default_notes_service() -> NotesService:
    root = Path.cwd() / "output"
    return NotesService(
        llm_factory=_default_llm, store=NotesStore(root, TranscriptStore(root))
    )


notes_service_factory: Callable[[], NotesService] = _default_notes_service

app = typer.Typer(no_args_is_help=True)


@app.callback()
def _root() -> None:
    """Turn YouTube lectures into study materials."""


@app.command()
def ingest(
    url: str,
    language: Annotated[str | None, typer.Option("--language")] = None,
    force: Annotated[bool, typer.Option("--force")] = False,
) -> None:
    """Save a video's captions to ./output/<video_id>."""
    result = service_factory().run(url, language, force)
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
) -> None:
    """Write study notes for a saved transcript to ./output/<video_id>."""
    result = notes_service_factory().run(url, force)
    if not result.ok:
        typer.echo(result.error_message, err=True)
        raise typer.Exit(1)
    typer.echo(result.output_path)


def main() -> None:
    app()
