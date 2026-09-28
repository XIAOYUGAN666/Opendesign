from __future__ import annotations

from app.agent.plugin_runtime.catalog import PluginToolCatalog

import contextlib
from types import SimpleNamespace
from uuid import uuid4

import pytest

import app.agent.agent as agent_module
from app.agent.run_context import EffectiveRunContext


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

    assert len(calls) == 1
    assert calls[0]["skills_root"].parent.name == "run-snapshots"


@pytest.mark.asyncio
async def test_execution_factory_uses_one_opened_session_and_its_task_scoped_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:8001")
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", "attachment-fixture")
    entered = 0
    exited = 0
    backend = object()
    session = SimpleNamespace(backend=backend)
    effective_run_context = EffectiveRunContext(
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=1,
        workspace_snapshot_id=uuid4(),
        workspace_run_lease_id=uuid4(),
        sandbox_generation=1,
        permission_profile="ask_user",
        permission_profile_revision=1,
        reviewer_route="human",
    )

    @contextlib.asynccontextmanager
    async def open_session(**_kwargs: object):
        nonlocal entered, exited
        entered += 1
        try:
            yield agent_module.OpenWorkspaceExecution(
                session=session,
                effective_run_context=effective_run_context,
            )
        finally:
            exited += 1

    calls: list[dict[str, object]] = []
    monkeypatch.setattr(agent_module, "open_workspace_execution", open_session)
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
    assert len(calls) == 1
    assert calls[0].pop("skills_root").parent.name == "run-snapshots"
    assert calls[0].pop("attachment_backend").scope.thread_id == effective_run_context.thread_id
    assert calls[0].pop("attachment_middleware").scope.workspace_id == effective_run_context.workspace_id
    assert calls == [
        {
            "backend": backend,
            "workspace_session": session,
            "effective_run_context": effective_run_context,
            "plugin_catalog": PluginToolCatalog(),
        }
    ]
