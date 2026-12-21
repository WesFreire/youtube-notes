from pathlib import Path
from typing import Annotated, Callable

import typer

from youtube_notes.ingest.service import IngestService
from youtube_notes.ingest.store import TranscriptStore


def _default_service() -> IngestService:
    from youtube_notes.ingest.captions import YoutubeCaptionClient
    from youtube_notes.ingest.metadata import YoutubeOEmbedClient

    return IngestService(
        captions=YoutubeCaptionClient(),
        metadata=YoutubeOEmbedClient(),
        store=TranscriptStore(Path.cwd() / "output"),
    )


service_factory: Callable[[], IngestService] = _default_service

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
    if result.warning:
        typer.echo(result.warning, err=True)
    if not result.ok:
        typer.echo(result.error_message, err=True)
        raise typer.Exit(1)
    typer.echo(result.output_dir)


def main() -> None:
    app()
