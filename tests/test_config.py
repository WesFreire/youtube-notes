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


@pytest.mark.parametrize("req", ["REL-25"])
def test_toml_reads_model_output_dir_and_language(req, tmp_path):
    (tmp_path / "youtube-notes.toml").write_text(
        'model = "toml-model"\noutput_dir = "notes-out"\nlanguage = "pt"\n'
    )

    config = load_app_config(tmp_path, {})

    assert config.model == "toml-model"
    assert config.language == "pt"


@pytest.mark.parametrize("req", ["REL-26"])
def test_env_model_wins_over_toml(req, tmp_path):
    (tmp_path / "youtube-notes.toml").write_text('model = "toml-model"\n')

    from_toml = load_app_config(tmp_path, {})
    from_env = load_app_config(tmp_path, {"YOUTUBE_NOTES_MODEL": "env-model"})

    assert from_toml.model == "toml-model"
    assert from_env.model == "env-model"


@pytest.mark.parametrize("req", ["REL-28"])
def test_api_key_comes_from_env_not_toml(req, tmp_path):
    (tmp_path / "youtube-notes.toml").write_text('model = "toml-model"\n')

    config = load_app_config(tmp_path, {"OPENAI_API_KEY": "env-key"})

    assert config.api_key == "env-key"
    assert config.model == "toml-model"


@pytest.mark.parametrize("req", ["REL-29"])
def test_toml_output_dir_sets_root_and_label(req, tmp_path):
    (tmp_path / "youtube-notes.toml").write_text('output_dir = "notes-out"\n')

    config = load_app_config(tmp_path, {})

    assert config.output_root == tmp_path / "notes-out"
    assert config.output_label == "notes-out"


@pytest.mark.parametrize(
    "contents",
    [
        "not toml [[[",
        'api_key = "secret"\n',
        'model = "m"\nextra = "no"\n',
        "model = 1\n",
    ],
)
@pytest.mark.parametrize("req", ["REL-30"])
def test_invalid_toml_raises(req, contents, tmp_path):
    from youtube_notes.config import InvalidConfig

    (tmp_path / "youtube-notes.toml").write_text(contents)

    with pytest.raises(InvalidConfig, match="Invalid config: youtube-notes.toml"):
        load_app_config(tmp_path, {})
