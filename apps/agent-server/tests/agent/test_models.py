import logging

import pytest
from langgraph.runtime import Runtime

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware import runtime_model
from app.agent.params.middleware.runtime_model import create_runtime_model_middleware
from app.agent.params.model import (
    MODEL_IDS,
    ModelSelection,
    ModelSelectionError,
    enabled_model_ids,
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
)
SETTINGS_WITH_OPENAI_GPT54 = Settings(
    deepseek_api_key="deepseek",
    openai_api_key="openai",
    langsmith_api_key=None,
    langsmith_project="opendesign-agent-local",
    langsmith_endpoint=None,
    langsmith_workspace_id=None,
    enabled_model_ids=("openai:gpt-5.4-2026-03-05",),
)


def test_model_ids_match_spec_order() -> None:
    assert MODEL_IDS == (
        "openai:gpt-5.4-2026-03-05",
        "openai:gpt-5.4-mini-2026-03-17",
        "openai:gpt-5.4-nano-2026-03-17",
        "deepseek:deepseek-v4-flash",
        "deepseek:deepseek-v4-pro",
    )


def test_enabled_model_ids_uses_server_enabled_subset() -> None:
    assert enabled_model_ids(SETTINGS) == ("openai:gpt-5.4-mini-2026-03-17",)


def test_missing_selection_is_rejected_without_fallback() -> None:
    with pytest.raises(ModelSelectionError, match="Runtime model selection is required"):
        resolve_model_selection(AgentRuntimeContext(), SETTINGS, logging.getLogger("test"))


def test_disabled_model_is_rejected_without_fallback(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    with pytest.raises(ModelSelectionError, match="disabled runtime model"):
        resolve_model_selection(
            AgentRuntimeContext(model="deepseek:deepseek-v4-pro"),
            SETTINGS,
            logging.getLogger("test"),
        )
    assert "model_selection_fallback" not in caplog.text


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
    middleware = create_runtime_model_middleware(
        SETTINGS_WITH_OPENAI_GPT54,
        logging.getLogger("test"),
    )
    monkeypatch.setattr(runtime_model, "create_model", lambda model_id, settings: fake_model)
    monkeypatch.setattr(runtime_model, "get_config", lambda: config)

    class FakeRequest:
        runtime = Runtime(
            context=AgentRuntimeContext(
                model="openai:gpt-5.4-2026-03-05",
                reasoning_effort="low",
            )
        )

        def override(self, **kwargs):
            return kwargs

    def handler(request):
        return request

    result = middleware.wrap_model_call(FakeRequest(), handler)

    assert result == {"model": ("bound-model", {"reasoning_effort": "low"})}
    assert fake_model.bound_kwargs == {"reasoning_effort": "low"}
    assert config["metadata"]["context.model"] == "openai:gpt-5.4-2026-03-05"
    assert config["metadata"]["context.reasoning_effort"] == "low"
