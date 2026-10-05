from __future__ import annotations

from typing import TypedDict

import pytest
from deepagents import create_deep_agent
from langchain.agents.middleware import (
    AgentMiddleware,
    AgentState,
    HumanInTheLoopMiddleware,
)
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command, interrupt

from tests.fixtures.phase0_grant_agent import builder


class BoundFakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


class TraceMiddleware(AgentMiddleware):
    def __init__(self, label: str, trace: list[str]) -> None:
        self._label = label
        self._trace = trace

    @property
    def name(self) -> str:
        return self._label

    def before_agent(self, state, runtime):
        self._trace.append(f"{self._label}.before_agent")
        return None

    def after_agent(self, state, runtime):
        self._trace.append(f"{self._label}.after_agent")
        return None

    def after_model(self, state, runtime):
        self._trace.append(f"{self._label}.after_model")
        return None

    def wrap_model_call(self, request, handler):
        self._trace.append(f"{self._label}.wrap_model.enter")
        try:
            return handler(request)
        finally:
            self._trace.append(f"{self._label}.wrap_model.exit")

    def wrap_tool_call(self, request, handler):
        self._trace.append(f"{self._label}.wrap_tool.enter")
        try:
            return handler(request)
        finally:
            self._trace.append(f"{self._label}.wrap_tool.exit")


class BarrierGrantState(AgentState):
    grants: list[dict[str, str]]
    allowed: bool


class GrantBarrierMiddleware(AgentMiddleware):
    state_schema = BarrierGrantState

    def after_model(self, state, runtime):
        message = state["messages"][-1]
        if not getattr(message, "tool_calls", None):
            return None
        response = interrupt(
            {
                "kind": "approval_required",
                "allowed_options": ["deny", "once", "thread"],
                "action_hash": "middleware-fixture-action",
            }
        )
        if (
            not isinstance(response, dict)
            or set(response) != {"interrupt_id", "option_id"}
            or not isinstance(response["interrupt_id"], str)
            or response["option_id"] not in {"deny", "once", "thread"}
        ):
            raise ValueError("invalid middleware approval response")
        grant = {
            "source_interrupt_id": response["interrupt_id"],
            "descriptor_hash": "middleware-fixture-descriptor",
        }
        return {
            "grants": [grant] if response["option_id"] == "thread" else [],
            "allowed": response["option_id"] != "deny",
        }

    def wrap_tool_call(self, request, handler):
        if request.state.get("allowed") is not True:
            raise RuntimeError("fixture tool execution denied")
        if not request.state.get("grants"):
            raise RuntimeError("fixture grant missing before tool execution")
        return handler(request)


@pytest.mark.parametrize("review", [False, True])
@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_conditional_hitl(review: bool, decision: str) -> None:
    calls: list[bool] = []

    @tool
    def effect(review: bool) -> str:
        """Record a harmless fixture effect."""
        calls.append(review)
        return "recorded"

    model = BoundFakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "effect",
                        "args": {"review": review},
                        "id": "effect-1",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="finished"),
        ]
    )
    graph = create_deep_agent(
        model=model,
        tools=[effect],
        middleware=[
            HumanInTheLoopMiddleware(
                interrupt_on={
                    "effect": {
                        "allowed_decisions": ["approve", "reject"],
                        "when": lambda request: request.tool_call["args"]["review"],
                    }
                }
            )
        ],
        checkpointer=InMemorySaver(),
    )
    config = {"configurable": {"thread_id": f"{review}-{decision}"}}
    first = graph.invoke({"messages": [{"role": "user", "content": "probe"}]}, config)
    if review:
        assert first["__interrupt__"] and calls == []
        graph.invoke(Command(resume={"decisions": [{"type": decision}]}), config)
        assert len(calls) == (1 if decision == "approve" else 0)
    else:
        assert not first.get("__interrupt__")
        assert calls == [False]


def test_two_model_call_middleware_order_is_complete() -> None:
    trace: list[str] = []

    @tool
    def effect() -> str:
        """Record one fixture tool call."""
        return "recorded"

    model = BoundFakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "effect",
                        "args": {},
                        "id": "effect-1",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="finished"),
        ]
    )
    graph = create_deep_agent(
        model=model,
        tools=[effect],
        middleware=[TraceMiddleware("outer", trace), TraceMiddleware("inner", trace)],
    )

    graph.invoke(
        {"messages": [{"role": "user", "content": "probe"}]},
        {"configurable": {"thread_id": "trace-order"}},
    )

    assert trace == [
        "outer.before_agent",
        "inner.before_agent",
        "outer.wrap_model.enter",
        "inner.wrap_model.enter",
        "inner.wrap_model.exit",
        "outer.wrap_model.exit",
        "inner.after_model",
        "outer.after_model",
        "outer.wrap_tool.enter",
        "inner.wrap_tool.enter",
        "inner.wrap_tool.exit",
        "outer.wrap_tool.exit",
        "outer.wrap_model.enter",
        "inner.wrap_model.enter",
        "inner.wrap_model.exit",
        "outer.wrap_model.exit",
        "inner.after_model",
        "outer.after_model",
        "inner.after_agent",
        "outer.after_agent",
    ]


class FailingGrantSaver(InMemorySaver):
    def put(self, config, checkpoint, metadata, new_versions):
        if checkpoint.get("channel_values", {}).get("grants"):
            raise OSError("fixture checkpoint write failed")
        return super().put(config, checkpoint, metadata, new_versions)


class AsyncFailingGrantSaver(InMemorySaver):
    async def aput(self, config, checkpoint, metadata, new_versions):
        if checkpoint.get("channel_values", {}).get("grants"):
            raise OSError("fixture async checkpoint write failed")
        return await super().aput(config, checkpoint, metadata, new_versions)


def test_grant_checkpoint_failure_prevents_execution() -> None:
    calls: list[str] = []
    graph = builder(lambda: calls.append("executed")).compile(
        checkpointer=FailingGrantSaver()
    )
    config = {"configurable": {"thread_id": "grant-save-failure"}}
    first = graph.invoke({"probe": "start"}, config, durability="sync")
    response = {"interrupt_id": first["__interrupt__"][0].id, "option_id": "thread"}
    with pytest.raises(OSError, match="checkpoint write failed"):
        graph.invoke(Command(resume=response), config, durability="sync")
    assert calls == []


def test_saved_grant_precedes_sync_execution() -> None:
    saver = InMemorySaver()
    config = {"configurable": {"thread_id": "grant-save-success"}}
    observed: list[object] = []

    def effect() -> None:
        checkpoint = saver.get_tuple(config)
        assert checkpoint is not None
        observed.append(checkpoint.checkpoint["channel_values"].get("grants"))

    graph = builder(effect).compile(checkpointer=saver)
    first = graph.invoke({"probe": "start"}, config, durability="sync")
    response = {"interrupt_id": first["__interrupt__"][0].id, "option_id": "thread"}
    graph.invoke(Command(resume=response), config, durability="sync")

    assert observed == [
        [
            {
                "source_interrupt_id": response["interrupt_id"],
                "descriptor_hash": "fixed-server-descriptor",
            }
        ]
    ]


@pytest.mark.parametrize(
    ("option_id", "expected_grants", "expected_calls"),
    [
        ("deny", [], 0),
        ("once", [], 1),
        ("thread", ["thread"], 1),
    ],
)
def test_grant_option_controls_side_effect_and_persisted_grant(
    option_id: str, expected_grants: list[str], expected_calls: int
) -> None:
    calls: list[str] = []
    graph = builder(lambda: calls.append("executed")).compile(
        checkpointer=InMemorySaver()
    )
    config = {"configurable": {"thread_id": f"grant-option-{option_id}"}}
    first = graph.invoke({"probe": "start"}, config, durability="sync")
    response = {"interrupt_id": first["__interrupt__"][0].id, "option_id": option_id}
    state = graph.invoke(Command(resume=response), config, durability="sync")

    assert calls == ["executed"] * expected_calls
    if expected_grants:
        assert state["grants"] == [
            {
                "source_interrupt_id": response["interrupt_id"],
                "descriptor_hash": "fixed-server-descriptor",
            }
        ]
    else:
        assert state["grants"] == []


def test_malformed_grant_response_prevents_side_effect() -> None:
    calls: list[str] = []
    graph = builder(lambda: calls.append("executed")).compile(
        checkpointer=InMemorySaver()
    )
    config = {"configurable": {"thread_id": "grant-malformed"}}
    graph.invoke({"probe": "start"}, config, durability="sync")

    with pytest.raises(ValueError, match="invalid approval response"):
        graph.invoke(
            Command(resume={"interrupt_id": "wrong", "option_id": "approve"}),
            config,
            durability="sync",
        )
    assert calls == []


@pytest.mark.asyncio
async def test_async_grant_checkpoint_failure_prevents_execution() -> None:
    calls: list[str] = []
    graph = builder(lambda: calls.append("executed")).compile(
        checkpointer=AsyncFailingGrantSaver()
    )
    config = {"configurable": {"thread_id": "async-grant-save-failure"}}
    first = await graph.ainvoke({"probe": "start"}, config, durability="sync")
    response = {"interrupt_id": first["__interrupt__"][0].id, "option_id": "thread"}

    with pytest.raises(OSError, match="async checkpoint write failed"):
        await graph.ainvoke(Command(resume=response), config, durability="sync")
    assert calls == []


@pytest.mark.asyncio
async def test_saved_grant_precedes_async_execution() -> None:
    saver = InMemorySaver()
    config = {"configurable": {"thread_id": "async-grant-save-success"}}
    observed: list[object] = []

    def effect() -> None:
        checkpoint = saver.get_tuple(config)
        assert checkpoint is not None
        observed.append(checkpoint.checkpoint["channel_values"].get("grants"))

    graph = builder(effect).compile(checkpointer=saver)
    first = await graph.ainvoke({"probe": "start"}, config, durability="sync")
    response = {"interrupt_id": first["__interrupt__"][0].id, "option_id": "thread"}
    await graph.ainvoke(Command(resume=response), config, durability="sync")

    persisted = await saver.aget_tuple(config)
    assert persisted is not None
    assert persisted.checkpoint["channel_values"]["grants"] == [
        {
            "source_interrupt_id": response["interrupt_id"],
            "descriptor_hash": "fixed-server-descriptor",
        }
    ]

    assert observed == [
        [
            {
                "source_interrupt_id": response["interrupt_id"],
                "descriptor_hash": "fixed-server-descriptor",
            }
        ]
    ]


def _barrier_graph(effect, *, checkpointer: InMemorySaver):
    @tool
    def protected_effect() -> str:
        """Perform the fixture-only protected side effect."""
        effect()
        return "recorded"

    model = BoundFakeModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "protected_effect",
                        "args": {},
                        "id": "protected-effect-1",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="finished"),
        ]
    )
    return create_deep_agent(
        model=model,
        tools=[protected_effect],
        middleware=[GrantBarrierMiddleware()],
        checkpointer=checkpointer,
    )


def test_middleware_grant_checkpoint_precedes_sync_tool_handler() -> None:
    saver = InMemorySaver()
    config = {"configurable": {"thread_id": "middleware-grant-sync"}}
    observed: list[object] = []

    def effect() -> None:
        checkpoint = saver.get_tuple(config)
        assert checkpoint is not None
        observed.append(checkpoint.checkpoint["channel_values"].get("grants"))

    graph = _barrier_graph(effect, checkpointer=saver)
    first = graph.invoke({"messages": [{"role": "user", "content": "probe"}]}, config)
    response = {"interrupt_id": first["__interrupt__"][0].id, "option_id": "thread"}
    graph.invoke(Command(resume=response), config, durability="sync")

    assert observed == [
        [
            {
                "source_interrupt_id": response["interrupt_id"],
                "descriptor_hash": "middleware-fixture-descriptor",
            }
        ]
    ]


def test_middleware_grant_checkpoint_failure_prevents_sync_tool_handler() -> None:
    calls: list[str] = []
    graph = _barrier_graph(
        lambda: calls.append("executed"), checkpointer=FailingGrantSaver()
    )
    config = {"configurable": {"thread_id": "middleware-grant-failure"}}
    first = graph.invoke({"messages": [{"role": "user", "content": "probe"}]}, config)
    response = {"interrupt_id": first["__interrupt__"][0].id, "option_id": "thread"}

    with pytest.raises(OSError, match="checkpoint write failed"):
        graph.invoke(Command(resume=response), config, durability="sync")
    assert calls == []


@pytest.mark.asyncio
async def test_middleware_grant_checkpoint_failure_prevents_async_tool_handler() -> None:
    calls: list[str] = []
    graph = _barrier_graph(
        lambda: calls.append("executed"), checkpointer=AsyncFailingGrantSaver()
    )
    config = {"configurable": {"thread_id": "middleware-grant-async-failure"}}
    first = await graph.ainvoke(
        {"messages": [{"role": "user", "content": "probe"}]}, config
    )
    response = {"interrupt_id": first["__interrupt__"][0].id, "option_id": "thread"}

    with pytest.raises(OSError, match="async checkpoint write failed"):
        await graph.ainvoke(Command(resume=response), config, durability="sync")
    assert calls == []
