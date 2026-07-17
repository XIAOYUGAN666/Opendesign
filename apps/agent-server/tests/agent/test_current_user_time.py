from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

import pytest
from deepagents import create_deep_agent
from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call
from langchain_core.language_models.fake_chat_models import (
    FakeListChatModel,
    FakeMessagesListChatModel,
)
from langchain_core.messages import AIMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.runtime import Runtime
from langgraph.types import Command, interrupt

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware import current_user_time
from app.agent.params.middleware.current_user_time import (
    create_current_user_time_middleware,
)


class BindableFakeListChatModel(FakeListChatModel):
    def bind_tools(self, tools: list[Any], **kwargs: Any) -> "BindableFakeListChatModel":
        return self


class BindableFakeMessagesListChatModel(FakeMessagesListChatModel):
    def bind_tools(
        self,
        tools: list[Any],
        **kwargs: Any,
    ) -> "BindableFakeMessagesListChatModel":
        return self


@tool
def await_approval() -> str:
    """Pause a test-only side effect until a human approves it."""
    decision = interrupt({"action": "approve-test-action"})
    return str(decision)


def _request(context: AgentRuntimeContext) -> ModelRequest:
    return ModelRequest(
        model=BindableFakeListChatModel(responses=["done"]),
        messages=[],
        system_message=SystemMessage(content="Base instructions."),
        runtime=Runtime(context=context),
        tools=[],
    )


async def _capture_request(request: ModelRequest) -> ModelRequest:
    middleware = create_current_user_time_middleware()
    captured: ModelRequest | None = None

    async def handler(updated_request: ModelRequest) -> ModelResponse:
        nonlocal captured
        captured = updated_request
        return ModelResponse(result=[AIMessage(content="done")])

    result = await middleware.awrap_model_call(request, handler)

    assert result.result == [AIMessage(content="done")]
    assert captured is not None
    return captured


def _time_block(request: ModelRequest) -> str:
    assert request.system_message is not None
    block = request.system_message.content_blocks[-1]
    assert block["type"] == "text"
    return block["text"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("time_zone", "local_datetime", "expected"),
    [
        (
            "Asia/Shanghai",
            datetime(2026, 7, 17, 14, 2, 50, tzinfo=timezone.utc),
            "2026-07-17T22:02:50+08:00",
        ),
        (
            "America/New_York",
            datetime(2026, 7, 17, 14, 2, 50, tzinfo=timezone.utc),
            "2026-07-17T10:02:50-04:00",
        ),
        (
            "America/New_York",
            datetime(2026, 1, 17, 14, 2, 50, tzinfo=timezone.utc),
            "2026-01-17T09:02:50-05:00",
        ),
    ],
)
async def test_current_user_time_formats_iana_time_zones_with_effective_offsets(
    monkeypatch: pytest.MonkeyPatch,
    time_zone: str,
    local_datetime: datetime,
    expected: str,
) -> None:
    monkeypatch.setattr(
        current_user_time,
        "_current_user_local_datetime",
        lambda zone: local_datetime.astimezone(zone),
    )

    updated = await _capture_request(_request(AgentRuntimeContext(user_time_zone=time_zone)))

    assert _time_block(updated) == (
        "Current user-local time:\n"
        f"- local_datetime: {expected}\n"
        f"- time_zone: {time_zone}"
    )


@pytest.mark.asyncio
async def test_current_user_time_converts_utc_day_boundary_to_the_user_date(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        current_user_time,
        "_current_user_local_datetime",
        lambda zone: datetime(2026, 7, 17, 23, 30, tzinfo=timezone.utc).astimezone(zone),
    )

    updated = await _capture_request(
        _request(AgentRuntimeContext(user_time_zone="Asia/Shanghai"))
    )

    assert "local_datetime: 2026-07-18T07:30:00+08:00" in _time_block(updated)


@pytest.mark.asyncio
async def test_current_user_time_keeps_the_original_system_message_and_request_unmodified(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        current_user_time,
        "_current_user_local_datetime",
        lambda zone: datetime(2026, 7, 17, 14, 2, 50, tzinfo=zone),
    )
    request = _request(AgentRuntimeContext(user_time_zone="Asia/Shanghai"))
    assert request.system_message is not None
    original_blocks = list(request.system_message.content_blocks)

    updated = await _capture_request(request)

    assert updated is not request
    assert updated.system_message is not request.system_message
    assert request.system_message.content_blocks == original_blocks
    assert updated.system_message is not None
    assert updated.system_message.content_blocks[:-1] == original_blocks
    assert _time_block(updated).startswith("Current user-local time:")


@pytest.mark.asyncio
async def test_current_user_time_omits_the_block_without_a_time_zone() -> None:
    request = _request(AgentRuntimeContext())

    updated = await _capture_request(request)

    assert updated is request
    assert updated.system_message is request.system_message
    assert "Current user-local time" not in str(updated.system_message.content)


@pytest.mark.asyncio
async def test_current_user_time_is_regenerated_for_each_model_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local_datetimes = iter(
        [
            datetime(2026, 7, 17, 14, 2, 50),
            datetime(2026, 7, 17, 14, 2, 51),
        ]
    )
    monkeypatch.setattr(
        current_user_time,
        "_current_user_local_datetime",
        lambda zone: next(local_datetimes).replace(tzinfo=zone),
    )

    first = await _capture_request(_request(AgentRuntimeContext(user_time_zone="Asia/Shanghai")))
    second = await _capture_request(_request(AgentRuntimeContext(user_time_zone="Asia/Shanghai")))

    assert "2026-07-17T14:02:50+08:00" in _time_block(first)
    assert "2026-07-17T14:02:51+08:00" in _time_block(second)


@pytest.mark.asyncio
async def test_current_user_time_is_not_saved_to_messages_or_checkpoint_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        current_user_time,
        "_current_user_local_datetime",
        lambda zone: datetime(2026, 7, 17, 14, 2, 50, tzinfo=zone),
    )
    checkpointer = InMemorySaver()
    agent = create_deep_agent(
        model=BindableFakeListChatModel(responses=["done"]),
        middleware=[create_current_user_time_middleware()],
        checkpointer=checkpointer,
        system_prompt="Base instructions.",
    )
    config = {"configurable": {"thread_id": "current-user-time-transience"}}

    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": "hello"}]},
        config=config,
        context=AgentRuntimeContext(user_time_zone="Asia/Shanghai"),
    )
    checkpoint = await agent.aget_state(config)

    assert all("Current user-local time" not in str(message.content) for message in result["messages"])
    assert "Current user-local time" not in str(checkpoint.values)
    assert "2026-07-17T14:02:50+08:00" not in str(checkpoint.values)


@pytest.mark.asyncio
async def test_resume_reuses_the_run_time_zone_but_generates_a_fresh_time_block(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = {"current": datetime(2026, 7, 17, 14, 2, 50)}
    captured_time_blocks: list[str] = []

    monkeypatch.setattr(
        current_user_time,
        "_current_user_local_datetime",
        lambda zone: clock["current"].replace(tzinfo=zone),
    )

    @wrap_model_call
    async def capture_model_request(request: ModelRequest, handler) -> ModelResponse:
        assert request.system_message is not None
        captured_time_blocks.append(request.system_message.content_blocks[-1]["text"])
        return await handler(request)

    checkpointer = InMemorySaver()
    agent = create_deep_agent(
        model=BindableFakeMessagesListChatModel(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "call-await-approval",
                            "name": "await_approval",
                            "args": {},
                        }
                    ],
                ),
                AIMessage(content="done"),
            ]
        ),
        tools=[await_approval],
        middleware=[create_current_user_time_middleware(), capture_model_request],
        checkpointer=checkpointer,
        system_prompt="Base instructions.",
    )
    config = {"configurable": {"thread_id": "current-user-time-resume"}}
    context = AgentRuntimeContext(user_time_zone="Asia/Shanghai")

    interrupted = await agent.ainvoke(
        {"messages": [{"role": "user", "content": "go"}]},
        config=config,
        context=context,
    )
    assert "__interrupt__" in interrupted
    assert "2026-07-17T14:02:50+08:00" in captured_time_blocks[-1]

    clock["current"] = datetime(2026, 7, 17, 14, 2, 51)
    resumed = await agent.ainvoke(
        Command(resume={"approved": True}),
        config=config,
        context=context,
    )
    checkpoint = await agent.aget_state(config)

    assert "2026-07-17T14:02:51+08:00" in captured_time_blocks[-1]
    assert "time_zone: Asia/Shanghai" in captured_time_blocks[-1]
    assert all("Current user-local time" not in str(message.content) for message in resumed["messages"])
    assert "2026-07-17T14:02:50+08:00" not in str(checkpoint.values)
    assert "2026-07-17T14:02:51+08:00" not in str(checkpoint.values)
