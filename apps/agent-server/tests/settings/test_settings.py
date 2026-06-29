import pytest

from app.settings import MissingSettingsError, load_settings


def test_load_settings_requires_openai_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("OPENDESIGN_ENABLED_MODEL_IDS", "openai:gpt-5.4-mini-2026-03-17")

    with pytest.raises(MissingSettingsError) as exc_info:
        load_settings()

    assert exc_info.value.missing == ("OPENAI_API_KEY",)
    assert "OPENAI_API_KEY" in str(exc_info.value)


def test_load_settings_requires_keys_for_enabled_model_providers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("OPENDESIGN_ENABLED_MODEL_IDS", raising=False)

    with pytest.raises(MissingSettingsError) as exc_info:
        load_settings()

    assert exc_info.value.missing == ("DEEPSEEK_API_KEY",)


def test_load_settings_requires_only_openai_when_only_openai_models_are_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("OPENDESIGN_ENABLED_MODEL_IDS", "openai:gpt-5.4-mini-2026-03-17")

    settings = load_settings()

    assert settings.enabled_model_ids == ("openai:gpt-5.4-mini-2026-03-17",)
    assert settings.deepseek_api_key == ""


def test_agent_settings_defaults_and_model_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    monkeypatch.delenv("LANGSMITH_PROJECT", raising=False)
    monkeypatch.delenv("LANGSMITH_ENDPOINT", raising=False)
    monkeypatch.delenv("LANGSMITH_WORKSPACE_ID", raising=False)
    monkeypatch.setenv(
        "OPENDESIGN_ENABLED_MODEL_IDS",
        "openai:gpt-5.4-mini-2026-03-17, openai:gpt-5.4-nano-2026-03-17",
    )

    settings = load_settings()

    assert settings.tavily_api_key is None
    assert settings.langsmith_api_key is None
    assert settings.langsmith_project == "opendesign-agent-local"
    assert settings.langsmith_endpoint is None
    assert settings.langsmith_workspace_id is None
    assert settings.enabled_model_ids == (
        "openai:gpt-5.4-mini-2026-03-17",
        "openai:gpt-5.4-nano-2026-03-17",
    )
    assert not hasattr(settings, "default_model_id")
    assert settings.model_timeout_seconds == 60.0
    assert settings.model_max_retries == 2
