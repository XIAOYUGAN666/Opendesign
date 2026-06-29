import pytest

from app.settings import load_settings


def test_load_settings_ignores_model_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    settings = load_settings()

    assert not hasattr(settings, "openai_api_key")
    assert not hasattr(settings, "deepseek_api_key")
    assert not hasattr(settings, "enabled_model_ids")
    assert not hasattr(settings, "model_timeout_seconds")
    assert not hasattr(settings, "model_max_retries")


def test_agent_settings_defaults_are_non_model_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    monkeypatch.delenv("LANGSMITH_PROJECT", raising=False)
    monkeypatch.delenv("LANGSMITH_ENDPOINT", raising=False)
    monkeypatch.delenv("LANGSMITH_WORKSPACE_ID", raising=False)

    settings = load_settings()

    assert settings.tavily_api_key is None
    assert settings.langsmith_api_key is None
    assert settings.langsmith_project == "opendesign-agent-local"
    assert settings.langsmith_endpoint is None
    assert settings.langsmith_workspace_id is None
    assert not hasattr(settings, "enabled_model_ids")
    assert not hasattr(settings, "default_model_id")


def test_settings_module_has_no_model_environment_coupling() -> None:
    import app.settings as settings_module

    source = settings_module.__loader__.get_source(settings_module.__name__)
    assert source is not None
    for forbidden in (
        "OPENAI_API_KEY",
        "DEEPSEEK_API_KEY",
        "OPENDESIGN_ENABLED_MODEL_IDS",
        "MODEL_IDS",
        "init_chat_model",
    ):
        assert forbidden not in source
