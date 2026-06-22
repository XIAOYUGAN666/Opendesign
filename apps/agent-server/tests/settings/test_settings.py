import pytest

from app.settings import MissingSettingsError, load_settings


REQUIRED = ("DEEPSEEK_API_KEY", "OPENAI_API_KEY")


def test_load_settings_requires_all_provider_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in REQUIRED:
        monkeypatch.delenv(key, raising=False)

    with pytest.raises(MissingSettingsError) as exc_info:
        load_settings()

    assert exc_info.value.missing == REQUIRED
    assert "DEEPSEEK_API_KEY" in str(exc_info.value)


def test_langsmith_key_is_optional(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in REQUIRED:
        monkeypatch.setenv(key, f"test-{key.lower()}")
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)

    settings = load_settings()

    assert settings.tavily_api_key is None
    assert settings.langsmith_api_key is None
    assert settings.model_timeout_seconds == 60.0
    assert settings.model_max_retries == 2
