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


@pytest.mark.parametrize("req", ["ING-23"])
def test_language_miss_exits_one_with_message(req, use_service, workdir):
    from fakes import FakeCaptionClient

    use_service(captions=FakeCaptionClient())

    result = runner.invoke(app, ["ingest", WATCH_URL, "--language", "de"])

    assert result.exit_code == 1
    assert result.stderr == (
        f"No transcript available for language de on video {VIDEO_ID}\n"
    )
    assert result.stdout == ""
    assert not (workdir / "output").exists()


@pytest.mark.parametrize("req", ["ING-25"])
def test_metadata_failure_warns_on_stderr_and_exits_zero(req, use_service, workdir):
    from fakes import FakeMetadataClient

    use_service(metadata=FakeMetadataClient(fail=True))

    result = runner.invoke(app, ["ingest", WATCH_URL])

    assert result.exit_code == 0
    assert result.stdout == f"./output/{VIDEO_ID}\n"
    assert result.stderr == f"Warning: could not fetch video metadata for {VIDEO_ID}\n"
    assert (workdir / "output" / VIDEO_ID / "transcript.json").is_file()


@pytest.mark.parametrize("req", ["ING-02"])
def test_cli_writes_both_files_under_output_video_id(req, use_service, workdir):
    use_service()

    runner.invoke(app, ["ingest", WATCH_URL])

    out = workdir / "output" / VIDEO_ID
    assert (out / "transcript.json").is_file()
    assert (out / "metadata.json").is_file()
