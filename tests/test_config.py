import pytest

from youtube_notes.config import load_app_config


@pytest.mark.parametrize("req", ["REL-31"])
def test_missing_toml_uses_output_and_env_model(req, tmp_path):
    config = load_app_config(
        tmp_path, {"YOUTUBE_NOTES_MODEL": "fixture-model", "OPENAI_API_KEY": "k"}
    )

    assert config.output_root == tmp_path / "output"
    assert config.output_label == "./output"
    assert config.language is None
    assert config.model == "fixture-model"
