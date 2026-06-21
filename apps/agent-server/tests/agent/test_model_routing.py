from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain.agents.middleware import ModelRequest
from langchain_core.runnables.config import var_child_runnable_config
from langchain_core.messages import HumanMessage
from langgraph.runtime import Runtime

from app.agent.model_routing import create_model_router, route_dynamic_model, score_conversation
from app.agent.models import AgentRuntimeContext


def test_short_plain_prompt_uses_flash() -> None:
    score = score_conversation([HumanMessage(content="解释这个截面")])
    assert score.total == 0
    assert route_dynamic_model(score) == "deepseek:deepseek-v4-flash"


def test_601_char_prompt_adds_one_point() -> None:
    score = score_conversation([HumanMessage(content="x" * 601)])
    assert score.total == 1


def test_code_is_sufficient_for_pro() -> None:
    score = score_conversation([HumanMessage(content="```python\nprint('x')\n```")])
    assert score.total == 2
    assert route_dynamic_model(score) == "deepseek:deepseek-v4-pro"


def test_eight_user_turns_and_complex_keyword_use_pro() -> None:
    messages = [HumanMessage(content=f"message {index}") for index in range(7)]
    messages.append(HumanMessage(content="请做完整实现"))
    score = score_conversation(messages)
    assert score.total == 2
    assert score.reasons == ("complex_keyword", "eight_user_turns")


def test_explicit_model_context_overrides_dynamic_routing() -> None:
    selected = object()
    fallback = object()
    models = {
        "openai:gpt-5.4-mini-2026-03-17": selected,
        "deepseek:deepseek-v4-flash": fallback,
        "deepseek:deepseek-v4-pro": object(),
    }
    logger = MagicMock()
    request = ModelRequest(
        model=fallback,
        messages=[HumanMessage(content="```python\nprint('x')\n```")],
        runtime=Runtime(context=AgentRuntimeContext(modelName="openai:gpt-5.4-mini-2026-03-17")),
    )
    handler = MagicMock(return_value="response")
    config = {"metadata": {}}
    token = var_child_runnable_config.set(config)

    try:
        router = create_model_router(models, logger)
        result = router.wrap_model_call(request, handler)
    finally:
        var_child_runnable_config.reset(token)

    assert result == "response"
    handler.assert_called_once()
    routed_request = handler.call_args.args[0]
    assert routed_request.model is selected
    assert config["metadata"]["resolved_model"] == "openai:gpt-5.4-mini-2026-03-17"


@pytest.mark.asyncio
async def test_model_router_supports_async_model_calls() -> None:
    selected = object()
    fallback = object()
    models = {
        "deepseek:deepseek-v4-flash": fallback,
        "deepseek:deepseek-v4-pro": selected,
    }
    logger = MagicMock()
    request = ModelRequest(
        model=fallback,
        messages=[HumanMessage(content="```python\nprint('x')\n```")],
        runtime=Runtime(context=AgentRuntimeContext(modelName="dynamic")),
    )
    handler = AsyncMock(return_value="response")
    config = {"metadata": {}}
    token = var_child_runnable_config.set(config)

    try:
        router = create_model_router(models, logger)
        result = await router.awrap_model_call(request, handler)
    finally:
        var_child_runnable_config.reset(token)

    assert result == "response"
    handler.assert_awaited_once()
    routed_request = handler.await_args.args[0]
    assert routed_request.model is selected
    assert config["metadata"]["resolved_model"] == "deepseek:deepseek-v4-pro"


@pytest.mark.asyncio
async def test_model_router_supports_langgraph_runtime_without_config() -> None:
    selected = object()
    fallback = object()
    models = {
        "deepseek:deepseek-v4-flash": fallback,
        "deepseek:deepseek-v4-pro": selected,
    }
    logger = MagicMock()
    request = ModelRequest(
        model=fallback,
        messages=[HumanMessage(content="```python\nprint('x')\n```")],
        runtime=Runtime(context=AgentRuntimeContext(modelName="dynamic")),
    )
    handler = AsyncMock(return_value="response")

    router = create_model_router(models, logger)
    result = await router.awrap_model_call(request, handler)

    assert result == "response"
    assert not hasattr(request.runtime, "config")
    handler.assert_awaited_once()
    routed_request = handler.await_args.args[0]
    assert routed_request.model is selected


@pytest.mark.asyncio
async def test_model_router_records_resolved_model_in_current_runnable_config() -> None:
    selected = object()
    fallback = object()
    models = {
        "deepseek:deepseek-v4-flash": fallback,
        "deepseek:deepseek-v4-pro": selected,
    }
    logger = MagicMock()
    request = ModelRequest(
        model=fallback,
        messages=[HumanMessage(content="```python\nprint('x')\n```")],
        runtime=Runtime(context=AgentRuntimeContext(modelName="dynamic")),
    )
    handler = AsyncMock(return_value="response")
    config = {"metadata": {}}
    token = var_child_runnable_config.set(config)

    try:
        router = create_model_router(models, logger)
        result = await router.awrap_model_call(request, handler)
    finally:
        var_child_runnable_config.reset(token)

    assert result == "response"
    assert config["metadata"]["resolved_model"] == "deepseek:deepseek-v4-pro"
