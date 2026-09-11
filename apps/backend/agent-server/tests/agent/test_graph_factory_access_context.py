from __future__ import annotations

import contextlib
from types import SimpleNamespace
from uuid import uuid4

import pytest

import app.agent.agent as agent_module


@pytest.mark.asyncio
async def test_introspection_factory_is_typed_two_argument_and_has_no_execution_side_effects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, object]] = []

    def build(**kwargs: object) -> object:
        calls.append(dict(kwargs))
        return "introspection-graph"

    monkeypatch.setattr(agent_module, "build_agent_graph", build)
    runtime = SimpleNamespace(execution_runtime=None)

    async with agent_module.agent({"configurable": {}}, runtime) as graph:
        assert graph == "introspection-graph"

    assert calls == [{}]


@pytest.mark.asyncio
async def test_execution_factory_uses_one_opened_session_and_its_official_sandbox(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entered = 0
    exited = 0
    sandbox = object()
    session = SimpleNamespace(managed=SimpleNamespace(sandbox=sandbox))

    @contextlib.asynccontextmanager
    async def open_session(**_kwargs: object):
        nonlocal entered, exited
        entered += 1
        try:
            yield session
        finally:
            exited += 1

    calls: list[dict[str, object]] = []
    monkeypatch.setattr(agent_module, "open_project_execution", open_session)
    monkeypatch.setattr(
        agent_module,
        "build_agent_graph",
        lambda **kwargs: calls.append(dict(kwargs)) or "execution-graph",
    )
    runtime = SimpleNamespace(execution_runtime=object())
    config = {
        "configurable": {
            "thread_id": str(uuid4()),
            "run_id": str(uuid4()),
        }
    }

    async with agent_module.agent(config, runtime) as graph:
        assert graph == "execution-graph"

    assert entered == exited == 1
    assert calls == [{"sandbox": sandbox, "project_session": session}]
