from app.runtime.model_adapters.openai_adapter import OpenAIAdapter


def test_gpt5_uses_minimum_timeout(monkeypatch):
    monkeypatch.setenv("OPENAI_TIMEOUT_SECONDS", "20")
    monkeypatch.setenv("OPENAI_COMPLEX_TIMEOUT_SECONDS", "45")
    monkeypatch.setenv("LLM_COMPLEX_PROMPT_CHARS", "800")
    monkeypatch.setenv("OPENAI_GPT5_MIN_TIMEOUT_SECONDS", "60")

    timeout = OpenAIAdapter._resolve_timeout_seconds("short prompt", "gpt-5-nano")

    assert timeout == 60.0


def test_non_gpt5_uses_base_timeout(monkeypatch):
    monkeypatch.setenv("OPENAI_TIMEOUT_SECONDS", "20")
    monkeypatch.setenv("OPENAI_COMPLEX_TIMEOUT_SECONDS", "45")
    monkeypatch.setenv("LLM_COMPLEX_PROMPT_CHARS", "800")
    monkeypatch.setenv("OPENAI_GPT5_MIN_TIMEOUT_SECONDS", "60")

    timeout = OpenAIAdapter._resolve_timeout_seconds("short prompt", "gpt-4o-mini")

    assert timeout == 20.0
