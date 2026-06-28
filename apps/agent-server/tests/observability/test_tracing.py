from __future__ import annotations

import json
import logging
from io import StringIO

from app.observability.tracing import configure_observability, langsmith_trace_context
from app.settings import Settings


def remove_json_handlers() -> None:
    root = logging.getLogger()
    for handler in list(root.handlers):
        if getattr(handler, "_opendesign_json", False):
            root.removeHandler(handler)


def test_configure_observability_installs_one_json_handler_and_filters_secrets(
    monkeypatch,
) -> None:
    remove_json_handlers()
    monkeypatch.delenv("LANGSMITH_TRACING", raising=False)
    stream = StringIO()
    settings = Settings("deepseek", "openai", "tavily", None)

    configure_observability(settings, stream=stream)
    configure_observability(settings, stream=stream)

    handlers = [handler for handler in logging.getLogger().handlers if getattr(handler, "_opendesign_json", False)]
    assert len(handlers) == 1
    assert "LANGSMITH_TRACING" not in __import__("os").environ

    logging.getLogger("agent.test").info(
        "thread_updated",
        extra={"thread_id": "abc", "api_key": "secret", "authorization": "bearer"},
    )

    payload = json.loads(stream.getvalue().strip().splitlines()[-1])
    assert payload["event"] == "thread_updated"
    assert payload["thread_id"] == "abc"
    assert payload["level"] == "INFO"
    assert "timestamp" in payload
    assert "secret" not in json.dumps(payload)
    assert "authorization" not in payload


def test_configure_observability_enables_langsmith_when_key_exists(monkeypatch) -> None:
    remove_json_handlers()
    monkeypatch.delenv("LANGSMITH_TRACING", raising=False)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    monkeypatch.delenv("LANGSMITH_PROJECT", raising=False)
    monkeypatch.delenv("LANGSMITH_ENDPOINT", raising=False)
    monkeypatch.delenv("LANGSMITH_WORKSPACE_ID", raising=False)
    stream = StringIO()
    settings = Settings(
        "deepseek",
        "openai",
        "tavily",
        "ls-test-key",
        "opendesign-mainline-local",
        "https://api.smith.langchain.com",
        "workspace-1",
    )

    configure_observability(settings, stream=stream)

    assert __import__("os").environ["LANGSMITH_TRACING"] == "true"
    assert __import__("os").environ["LANGSMITH_API_KEY"] == "ls-test-key"
    assert __import__("os").environ["LANGSMITH_PROJECT"] == "opendesign-mainline-local"
    assert __import__("os").environ["LANGSMITH_ENDPOINT"] == "https://api.smith.langchain.com"
    assert __import__("os").environ["LANGSMITH_WORKSPACE_ID"] == "workspace-1"


def test_langsmith_trace_context_exposes_stable_index_fields() -> None:
    context = langsmith_trace_context(
        {
            "task_class": "current_lookup",
            "route": "deterministic",
            "workflow_profile": "current_lookup",
            "policy_id": "harness:current_lookup",
            "policy_version": 1,
            "mcp_runtime_revision": 3,
            "error_class": None,
        }
    )

    assert context["metadata"] == {
        "task_class": "current_lookup",
        "route": "deterministic",
        "workflow_profile": "current_lookup",
        "policy_id": "harness:current_lookup",
        "policy_version": 1,
        "mcp_runtime_revision": 3,
        "error_class": None,
    }
    assert "task_class:current_lookup" in context["tags"]
    assert "route:deterministic" in context["tags"]
    assert "workflow:current_lookup" in context["tags"]
