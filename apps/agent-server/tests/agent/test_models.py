import logging

import pytest
from langgraph.runtime import Runtime

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware import runtime_model
from app.agent.params.middleware.runtime_model import RuntimeModelMiddleware
from app.agent.params.model import (
    DEFAULT_MODEL_ID,
    MODEL_IDS,
    ModelSelection,
    create_enabled_model_catalog,
    resolve_model_selection,
)
from app.settings import Settings


SETTINGS = Settings(
    deepseek_api_key="deepseek",
    openai_api_key="openai",
    langsmith_api_key=None,
    langsmith_project="opendesign-agent-local",
    langsmith_endpoint=None,
    langsmith_workspace_id=None,
    enabled_model_ids=("openai:gpt-5.4-mini-2026-03-17",),
    default_model_id="openai:gpt-5.4-mini-2026-03-17",
)


def test_model_ids_match_spec_order() -> None:
    assert MODEL_IDS == (
        "openai:gpt-5.4-2026-03-05",
        "openai:gpt-5.4-mini-2026-03-17",
        "openai:gpt-5.4-nano-2026-03-17",
        "deepseek:deepseek-v4-flash",
        "deepseek:deepseek-v4-pro",
    )
    assert DEFAULT_MODEL_ID == "openai:gpt-5.4-mini-2026-03-17"


def test_enabled_catalog_uses_server_enabled_subset() -> None:
    catalog = create_enabled_model_catalog(SETTINGS)
    assert tuple(catalog) == ("openai:gpt-5.4-mini-2026-03-17",)


def test_missing_selection_uses_server_default() -> None:
    selection = resolve_model_selection(AgentRuntimeContext(), SETTINGS, logging.getLogger("test"))
    assert selection == ModelSelection(model="openai:gpt-5.4-mini-2026-03-17", reasoning_effort=None)


def test_disabled_model_falls_back_to_default_and_records_metadata(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    selection = resolve_model_selection(
        AgentRuntimeContext(model="deepseek:deepseek-v4-pro"),
        SETTINGS,
        logging.getLogger("test"),
    )
    assert selection.model == "openai:gpt-5.4-mini-2026-03-17"
    assert "model_selection_fallback" in caplog.text


def test_openai_reasoning_effort_is_validated() -> None:
    selection = resolve_model_selection(
        AgentRuntimeContext(
            model="openai:gpt-5.4-nano-2026-03-17",
            reasoning_effort="xhigh",
        ),
        Settings(
            **{
                **SETTINGS.__dict__,
                "enabled_model_ids": ("openai:gpt-5.4-nano-2026-03-17",),
                "default_model_id": "openai:gpt-5.4-nano-2026-03-17",
            }
        ),
        logging.getLogger("test"),
    )
    assert selection.reasoning_effort is None


def test_runtime_model_middleware_records_selection_in_runnable_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    config = {"metadata": {}}

    class FakeModel:
        def __init__(self) -> None:
            self.bound_kwargs: dict[str, str] | None = None

        def bind(self, **kwargs):
            self.bound_kwargs = kwargs
            return ("bound-model", kwargs)

    fake_model = FakeModel()
    middleware = RuntimeModelMiddleware(
        {"openai:gpt-5.4-mini-2026-03-17": fake_model},
        SETTINGS,
        logging.getLogger("test"),
    )

    class FakeRequest:
        runtime = Runtime(
            context=AgentRuntimeContext(
                model="openai:gpt-5.4-mini-2026-03-17",
                reasoning_effort="low",
            )
        )

        def override(self, **kwargs):
            return kwargs

    monkeypatch.setattr(runtime_model, "get_config", lambda: config)

    result = middleware._override_request(FakeRequest())

    assert result == {"model": ("bound-model", {"reasoning_effort": "low"})}
    assert fake_model.bound_kwargs == {"reasoning_effort": "low"}
    assert config["metadata"]["context.model"] == "openai:gpt-5.4-mini-2026-03-17"
    assert config["metadata"]["context.reasoning_effort"] == "low"
