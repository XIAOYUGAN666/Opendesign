import logging

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.runtime import Runtime

from app.agent.params.context_schema import AgentRuntimeContext
import app.agent.params.middleware.runtime.model as runtime_model
from app.agent.params.middleware.runtime import (
    coerce_runtime_context,
    create_runtime_model_middleware,
)
from app.agent.params.model import (
    BOOTSTRAP_MODEL_ID,
    MODEL_INIT_KWARGS,
    MODEL_IDS,
    MODEL_REASONING_EFFORTS,
    MissingModelEnvironmentError,
    ModelEnvironment,
    ModelSelection,
    ModelSelectionError,
    create_model,
    load_model_environment,
    resolve_model_selection,
)


MODEL_ENV = ModelEnvironment(openai_api_key="openai", deepseek_api_key="deepseek")


def test_model_ids_match_spec_order() -> None:
    assert MODEL_IDS == (
        "deepseek:deepseek-flash",
        "deepseek:deepseek-v4-pro",
        "openai:gpt-6-luna",
    )


def test_model_environment_requires_both_fixed_agent_provider_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    with pytest.raises(MissingModelEnvironmentError) as exc_info:
        load_model_environment()

    assert exc_info.value.missing == ("OPENAI_API_KEY", "DEEPSEEK_API_KEY")


def test_model_environment_reads_both_fixed_agent_provider_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "openai")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek")

    environment = load_model_environment()

    assert environment == MODEL_ENV


def test_missing_selection_falls_back_to_bootstrap_model() -> None:
    selection = resolve_model_selection(AgentRuntimeContext(), logging.getLogger("test"))

    assert selection == ModelSelection(model=BOOTSTRAP_MODEL_ID, reasoning_effort=None)


def test_flat_dict_runtime_context_selects_model() -> None:
    context = coerce_runtime_context(
        {
            "model": "openai:gpt-6-luna",
            "reasoning_effort": "medium",
        }
    )

    selection = resolve_model_selection(context, logging.getLogger("test"))

    assert isinstance(context, AgentRuntimeContext)
    assert selection.model == "openai:gpt-6-luna"
    assert selection.reasoning_effort == "medium"


def test_unknown_model_is_rejected_without_fallback(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    context = type(
        "RuntimeContext",
        (),
        {"model": "provider:unknown", "reasoning_effort": None},
    )()
    with pytest.raises(ModelSelectionError, match="Unknown runtime model"):
        resolve_model_selection(context, logging.getLogger("test"))
    assert "model_selection_fallback" not in caplog.text


def test_openai_reasoning_effort_is_validated() -> None:
    selection = resolve_model_selection(
        AgentRuntimeContext(
            model="openai:gpt-6-luna",
            reasoning_effort="max",
        ),
        logging.getLogger("test"),
    )
    assert selection.reasoning_effort == "max"


def test_openai_none_reasoning_effort_is_sent_explicitly() -> None:
    selection = ModelSelection(model="openai:gpt-6-luna", reasoning_effort="none")
    assert runtime_model._reasoning_bind_kwargs(selection) == {
        "reasoning": {"effort": "none"}
    }


def test_deepseek_reasoning_effort_is_validated() -> None:
    selection = resolve_model_selection(
        AgentRuntimeContext(
            model="deepseek:deepseek-flash",
            reasoning_effort="high",
        ),
        logging.getLogger("test"),
    )
    assert selection.reasoning_effort == "high"


def test_deepseek_rejects_unsupported_reasoning_effort() -> None:
    with pytest.raises(ModelSelectionError, match="does not support reasoning effort"):
        resolve_model_selection(
            AgentRuntimeContext(
                model="deepseek:deepseek-v4-pro",
                reasoning_effort="xhigh",
            ),
            logging.getLogger("test"),
        )


def test_model_reasoning_efforts_are_provider_specific() -> None:
    assert MODEL_REASONING_EFFORTS["openai:gpt-6-luna"] == {
        "none",
        "low",
        "medium",
        "high",
        "xhigh",
        "max",
    }
    assert MODEL_REASONING_EFFORTS["deepseek:deepseek-flash"] == {"low", "high", "max"}
    assert MODEL_REASONING_EFFORTS["deepseek:deepseek-v4-pro"] == {"high", "max"}


def test_model_client_retry_is_not_configured_in_catalog() -> None:
    assert all("max_retries" not in kwargs for kwargs in MODEL_INIT_KWARGS.values())


def test_create_model_uses_fixed_catalog_kwargs_and_provider_key(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_init_chat_model(model_id: str, **kwargs):
        captured["model_id"] = model_id
        captured["kwargs"] = kwargs
        return ("model", model_id, kwargs)

    monkeypatch.setattr(
        "app.agent.params.model.factory.init_chat_model",
        fake_init_chat_model,
    )

    from app.agent.params.model.factory import create_model

    model = create_model("openai:gpt-6-luna", MODEL_ENV)

    assert model[0] == "model"
    assert captured["model_id"] == "openai:gpt-6-luna"
    assert captured["kwargs"] == {
        **MODEL_INIT_KWARGS["openai:gpt-6-luna"],
        "api_key": "openai",
    }
    assert captured["kwargs"]["use_responses_api"] is True


def test_deepseek_model_payload_preserves_reasoning_content_for_tool_turn() -> None:
    model = create_model("deepseek:deepseek-flash", MODEL_ENV)

    payload = model._get_request_payload(
        [
            HumanMessage(content="需要查一下"),
            AIMessage(
                content="",
                additional_kwargs={"reasoning_content": "我需要调用工具。"},
                tool_calls=[{"name": "lookup", "args": {}, "id": "call_1"}],
            ),
            ToolMessage(content="工具结果", tool_call_id="call_1"),
        ]
    )

    assistant_message = payload["messages"][1]
    assert assistant_message["role"] == "assistant"
    assert assistant_message["reasoning_content"] == "我需要调用工具。"


def test_deepseek_model_payload_removes_tool_choice_while_preserving_tools() -> None:
    model = create_model("deepseek:deepseek-flash", MODEL_ENV)
    tools = [
        {
            "type": "function",
            "function": {
                "name": "lookup",
                "description": "Look up external context.",
                "parameters": {
                    "type": "object",
                    "properties": {},
                },
            },
        }
    ]

    payload = model._get_request_payload(
        [HumanMessage(content="需要查一下")],
        tools=tools,
        tool_choice="auto",
    )

    assert payload["tools"] == tools
    assert "tool_choice" not in payload


@pytest.mark.asyncio
async def test_runtime_model_middleware_records_selection_in_runnable_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    config = {"metadata": {}}

    class FakeModel:
        def __init__(self) -> None:
            self.bound_kwargs: dict[str, str] | None = None

        def bind(self, **kwargs):
            self.bound_kwargs = kwargs
            return ("bound-model", kwargs)

    fake_model = FakeModel()
    middleware = create_runtime_model_middleware(
        MODEL_ENV,
        logging.getLogger("test"),
    )
    monkeypatch.setattr(
        runtime_model,
        "create_model",
        lambda model_id, environment: fake_model,
    )
    monkeypatch.setattr(runtime_model, "get_config", lambda: config)

    class FakeRequest:
        runtime = Runtime(
            context=AgentRuntimeContext(
                model="openai:gpt-6-luna",
                reasoning_effort="low",
            )
        )

        def override(self, **kwargs):
            return kwargs

    handler_called = False

    async def handler(request):
        nonlocal handler_called
        handler_called = True
        return request

    assert "wrap_model_call" not in type(middleware).__dict__
    assert "awrap_model_call" in type(middleware).__dict__

    result = await middleware.awrap_model_call(FakeRequest(), handler)

    assert handler_called is True
    assert result == {
        "model": ("bound-model", {"reasoning": {"effort": "low", "summary": "auto"}})
    }
    assert fake_model.bound_kwargs == {
        "reasoning": {"effort": "low", "summary": "auto"}
    }
    assert config["metadata"]["context.model"] == "openai:gpt-6-luna"
    assert config["metadata"]["context.reasoning_effort"] == "low"


@pytest.mark.asyncio
async def test_runtime_model_middleware_metadata_allowlist_excludes_full_runtime_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config: dict[str, object] = {"metadata": {}}

    class FakeModel:
        def bind(self, **kwargs):
            del kwargs
            return self

    middleware = create_runtime_model_middleware(
        MODEL_ENV,
        logging.getLogger("test"),
    )
    monkeypatch.setattr(runtime_model, "create_model", lambda *_: FakeModel())
    monkeypatch.setattr(runtime_model, "get_config", lambda: config)

    class FakeRequest:
        runtime = Runtime(
            context=AgentRuntimeContext(
                model="openai:gpt-6-luna",
                reasoning_effort="low",
                web_search_enabled=True,
                user_time_zone="America/New_York",
            )
        )

        def override(self, **kwargs):
            return kwargs

    async def handler(request):
        return request

    await middleware.awrap_model_call(FakeRequest(), handler)

    metadata = config["metadata"]
    assert isinstance(metadata, dict)
    assert set(metadata).issubset(
        {"context.model", "context.reasoning_effort"}
    )
    assert "context.user_time_zone" not in metadata
    assert all("time" not in key.lower() for key in metadata)
    rendered = repr(metadata)
    for forbidden in (
        "America/New_York",
        "2026-07-17T14:02:50-04:00",
        "user_time_zone",
        "web_search_enabled",
        "api-key",
        "http://endpoint.example",
        "thread-id",
        "C:\\workspace",
        "process-id",
        "localhost:8765",
    ):
        assert forbidden not in rendered


@pytest.mark.asyncio
async def test_runtime_model_middleware_binds_deepseek_reasoning_effort(monkeypatch: pytest.MonkeyPatch) -> None:
    config = {"metadata": {}}

    class FakeModel:
        def __init__(self) -> None:
            self.bound_kwargs: dict[str, str] | None = None

        def bind(self, **kwargs):
            self.bound_kwargs = kwargs
            return ("bound-model", kwargs)

    fake_model = FakeModel()
    middleware = create_runtime_model_middleware(
        MODEL_ENV,
        logging.getLogger("test"),
    )
    monkeypatch.setattr(
        runtime_model,
        "create_model",
        lambda model_id, environment: fake_model,
    )
    monkeypatch.setattr(runtime_model, "get_config", lambda: config)

    class FakeRequest:
        runtime = Runtime(
            context=AgentRuntimeContext(
                model="deepseek:deepseek-v4-pro",
                reasoning_effort="max",
            )
        )

        def override(self, **kwargs):
            return kwargs

    handler_called = False

    async def handler(request):
        nonlocal handler_called
        handler_called = True
        return request

    assert "wrap_model_call" not in type(middleware).__dict__
    assert "awrap_model_call" in type(middleware).__dict__

    result = await middleware.awrap_model_call(FakeRequest(), handler)

    assert handler_called is True
    assert result == {"model": ("bound-model", {"reasoning_effort": "max"})}
    assert fake_model.bound_kwargs == {"reasoning_effort": "max"}
    assert config["metadata"]["context.model"] == "deepseek:deepseek-v4-pro"
    assert config["metadata"]["context.reasoning_effort"] == "max"
