import pytest
from typer.testing import CliRunner

from conftest import VIDEO_ID, WATCH_URL
from youtube_notes.cli import app

runner = CliRunner()


@pytest.mark.parametrize("req", ["ING-03"])
def test_success_prints_output_path_and_exits_zero(req, use_service, workdir):
    use_service()

    result = runner.invoke(app, ["ingest", WATCH_URL])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}\n"
    assert (workdir / "output" / VIDEO_ID / "transcript.json").is_file()


@pytest.mark.parametrize("req", ["ING-02"])
def test_cli_writes_both_files_under_output_video_id(req, use_service, workdir):
    use_service()

    runner.invoke(app, ["ingest", WATCH_URL])

    out = workdir / "output" / VIDEO_ID
    assert (out / "transcript.json").is_file()
    assert (out / "metadata.json").is_file()
