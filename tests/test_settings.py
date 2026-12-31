import pytest

from bugfix.settings import ConfigError, load_settings


@pytest.fixture(autouse=True)
def no_real_settings(monkeypatch):
    for name in ["LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY", "LLM_RPM"]:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def env_file(tmp_path):
    path = tmp_path / ".env"
    path.write_text("LLM_API_KEY=file-key\n")
    return path


def test_defaults_are_gemini_flash_lite(env_file):
    settings = load_settings(env_file=env_file)
    assert settings.base_url == "https://generativelanguage.googleapis.com/v1beta/openai/"
    assert settings.model == "gemini-3.5-flash-lite"
    assert settings.rpm == 10
    assert settings.api_key == "file-key"


def test_environment_wins_over_the_file(env_file, monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://api.deepseek.com")
    monkeypatch.setenv("LLM_MODEL", "other-model")
    monkeypatch.setenv("LLM_API_KEY", "env-key")
    monkeypatch.setenv("LLM_RPM", "2.5")
    settings = load_settings(env_file=env_file)
    assert (settings.base_url, settings.model) == ("https://api.deepseek.com", "other-model")
    assert (settings.api_key, settings.rpm) == ("env-key", 2.5)


def test_model_argument_wins_over_everything(env_file, monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "env-model")
    assert load_settings(model="flag-model", env_file=env_file).model == "flag-model"


def test_missing_key_explains_what_to_do(tmp_path):
    (tmp_path / ".env").write_text("LLM_API_KEY=\n")
    with pytest.raises(ConfigError, match="LLM_API_KEY"):
        load_settings(env_file=tmp_path / ".env")


@pytest.mark.parametrize("rpm", ["fast", "0", "-1", "nan"])
def test_bad_rate_limit_is_refused(env_file, monkeypatch, rpm):
    monkeypatch.setenv("LLM_RPM", rpm)
    with pytest.raises(ConfigError, match="LLM_RPM"):
        load_settings(env_file=env_file)


def test_key_is_not_shown_when_settings_are_printed(env_file):
    assert "file-key" not in repr(load_settings(env_file=env_file))
