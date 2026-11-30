import logging

import pytest
from langchain.agents.middleware import ModelRequest
from langchain_core.tools import StructuredTool
from langgraph.runtime import Runtime
from langchain_openai import ChatOpenAI
from src.agent.models.deepseek_responses import DeepSeekResponses

from src.agent.runtime.context import AgentRuntimeContext
import src.agent.middleware.runtime.model as runtime_model
from src.agent.middleware.runtime import (
    coerce_runtime_context,
    create_runtime_model_middleware,
)
from src.agent.models import (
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
        "openai:gpt-6.1-terra",
    )


def test_model_environment_requires_at_least_one_provider_key(monkeypatch: pytest.MonkeyPatch) -> None:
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


@pytest.mark.parametrize(
    "effort", ["none", "low", "medium", "high", "xhigh", "max"]
)
def test_terra_runtime_selection_accepts_openai_reasoning_efforts(effort: str) -> None:
    selection = resolve_model_selection(
        AgentRuntimeContext(model="openai:gpt-6.1-terra", reasoning_effort=effort),
        logging.getLogger("test"),
    )
    assert selection.model == "openai:gpt-6.1-terra"
    assert selection.reasoning_effort == effort
    reasoning = {"effort": effort}
    if effort != "none":
        reasoning["summary"] = "detailed"
    assert runtime_model._reasoning_bind_kwargs(selection) == {"reasoning": reasoning}


def test_terra_uses_responses_with_local_reasoning_continuity() -> None:
    model = create_model("openai:gpt-6.1-terra", MODEL_ENV)

    assert isinstance(model, ChatOpenAI)
    assert model.model_name == "gpt-6.1-terra"
    assert model.use_responses_api is True
    assert model.store is False
    assert model.include == ["reasoning.encrypted_content"]
    assert model.reasoning == {"summary": "detailed"}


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


@pytest.mark.asyncio
@pytest.mark.parametrize("model_id", ["openai:gpt-6-luna", "deepseek:deepseek-flash"])
async def test_mcp_bindings_preserve_optional_arguments(model_id):
    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}, "parent": {"type": "string"}},
        "required": ["name"],
    }
    connector = StructuredTool.from_function(
        lambda **arguments: None, name="fixture__create_layer", description="Create a layer.",
        args_schema=schema, metadata={"plugin_package_id": "fixture"},
    )
    native = StructuredTool.from_function(
        lambda: None, name="native_status", description="Read status.",
    )
    model = create_model(model_id, MODEL_ENV)
    request = ModelRequest(model=model, messages=[], tools=[connector, native])

    async def bind(projected):
        assert projected.tools[1] is native
        if model_id.startswith("deepseek:"):
            assert projected.tools[0] is connector
            return
        tool, _ = projected.model.bind_tools(projected.tools).kwargs["tools"]
        assert tool["function"]["strict"] is False
        assert tool["function"]["parameters"] == schema

    await runtime_model.project_mcp_tool_schemas.awrap_model_call(request, bind)
    assert connector.args_schema == schema


def test_create_model_uses_fixed_catalog_kwargs_and_provider_key(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_init_chat_model(model_id: str, **kwargs):
        captured["model_id"] = model_id
        captured["kwargs"] = kwargs
        return ("model", model_id, kwargs)

    monkeypatch.setattr(
        "src.agent.models.factory.init_chat_model",
        fake_init_chat_model,
    )

    from src.agent.models.factory import create_model

    model = create_model("openai:gpt-6-luna", MODEL_ENV)

    assert model[0] == "model"
    assert captured["model_id"] == "openai:gpt-6-luna"
    assert captured["kwargs"] == {
        **MODEL_INIT_KWARGS["openai:gpt-6-luna"],
        "api_key": "openai",
    }
    assert captured["kwargs"]["use_responses_api"] is True


@pytest.mark.parametrize(
    "model_id,provider_model",
    [
        ("deepseek:deepseek-flash", "deepseek-flash"),
        ("deepseek:deepseek-v4-pro", "deepseek-v4-pro"),
    ],
)
def test_deepseek_models_use_native_responses_transport_and_endpoint(
    model_id: str, provider_model: str
) -> None:
    model = create_model(model_id, MODEL_ENV)

    assert isinstance(model, DeepSeekResponses)
    assert model.model == provider_model
    assert model.base_url.rstrip("/") == "https://api.deepseek.com"
    assert model.disable_streaming is False
    assert model.api_key.get_secret_value() == "deepseek"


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
        "model": ("bound-model", {"reasoning": {"effort": "low", "summary": "detailed"}})
    }
    assert fake_model.bound_kwargs == {
        "reasoning": {"effort": "low", "summary": "detailed"}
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
                web_access_enabled=True,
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
        "web_access_enabled",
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


@pytest.mark.parametrize("provider,key_name,model_id", [
    ("openai", "OPENAI_API_KEY", "openai:gpt-6-luna"),
    ("deepseek", "DEEPSEEK_API_KEY", "deepseek:deepseek-flash"),
])
def test_selected_model_requires_its_own_key_not_other_provider_or_search(provider, key_name, model_id, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-search")
    other_key = "DEEPSEEK_API_KEY" if provider == "openai" else "OPENAI_API_KEY"
    monkeypatch.setenv(other_key, "synthetic-other")
    monkeypatch.delenv(key_name, raising=False)
    env = load_model_environment()
    with pytest.raises(MissingModelEnvironmentError) as error:
        create_model(model_id, env)
    assert error.value.missing == (key_name,)

def test_bootstrap_model_remains_deepseek_when_its_key_is_missing():
    from src.agent.models.factory import create_model_param
    model = create_model_param(model_environment=ModelEnvironment(openai_api_key="synthetic-openai", deepseek_api_key=""))
    assert isinstance(model, DeepSeekResponses)
    assert model.model == "deepseek-flash"


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["sync", "async"])
async def test_missing_deepseek_bootstrap_key_fails_on_call_without_http(monkeypatch, mode):
    from unittest.mock import AsyncMock, Mock
    from langchain_core.messages import HumanMessage
    from src.agent.models.factory import create_model_param
    model = create_model_param(model_environment=ModelEnvironment(openai_api_key="synthetic-openai", deepseek_api_key=""))
    assert isinstance(model, DeepSeekResponses)
    sync_send, async_send = Mock(), AsyncMock()
    monkeypatch.setattr(model.client._client, "send", sync_send)
    monkeypatch.setattr(model.async_client._client, "send", async_send)
    with pytest.raises(MissingModelEnvironmentError) as error:
        if mode == "sync":
            model.invoke([HumanMessage(content="synthetic")])
        else:
            await model.ainvoke([HumanMessage(content="synthetic")])
    assert error.value.missing == ("DEEPSEEK_API_KEY",)
    sync_send.assert_not_called()
    async_send.assert_not_called()
