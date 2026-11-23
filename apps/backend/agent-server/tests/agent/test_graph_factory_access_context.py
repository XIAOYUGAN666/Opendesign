from __future__ import annotations

from app.agent.plugin_runtime.catalog import PluginToolCatalog

import contextlib
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

import app.agent.agent as agent_module
from app.agent.run_context import EffectiveRunContext


@pytest.fixture(autouse=True)
def isolated_inspection_cache(monkeypatch):
    from app.agent.inspection import InspectionGraphCache

    # Patch the actual bound function owner: export tests reimport modules.
    monkeypatch.setitem(
        agent_module.get_inspection_graph.__globals__, "_cache", InspectionGraphCache()
    )


async def acquire_fixture_scope(monkeypatch, scope):
    from app.agent.plugin_runtime.composition import PluginRuntimeComposition
    composition = PluginRuntimeComposition()
    monkeypatch.setitem(agent_module.borrow_logical_catalog.__wrapped__.__globals__, "get_plugin_runtime_composition", lambda: composition)
    composition.admissions.open(scope.reference, scope.thread_id)


@pytest.mark.asyncio
async def test_introspection_factory_is_typed_two_argument_and_has_no_execution_side_effects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, object]] = []

    def build(**kwargs: object) -> object:
        calls.append(dict(kwargs))
        return "introspection-graph"

    monkeypatch.setattr(agent_module, "build_agent_graph", build)
    monkeypatch.setattr(agent_module, "resolve_logical_scope", lambda *_: (_ for _ in ()).throw(AssertionError("inspection must not capture resources")))
    monkeypatch.setattr(agent_module, "resolve_logical_scope", lambda *_: (_ for _ in ()).throw(AssertionError("inspection must not resolve or acquire a scope")))
    monkeypatch.setattr(agent_module, "load_api_server_environment", lambda *_: (_ for _ in ()).throw(AssertionError("inspection must not load execution environment")))
    runtime = SimpleNamespace(execution_runtime=None)

    async with agent_module.agent({"configurable": {}}, runtime) as graph:
        assert graph == "introspection-graph"

    assert len(calls) == 1
    assert calls[0]["skills_root"].name == "empty"
    assert calls[0]["workspace_session"] is not None
    assert calls[0]["attachment_middleware"].client is None
    assert calls[0]["attachment_backend"].client is None
    assert calls[0]["model_environment"].openai_api_key == "inspection-only"


@pytest.mark.asyncio
async def test_inspection_and_execution_factories_have_identical_production_topology(monkeypatch, tmp_path):
    from app.agent.params.model.environment import ModelEnvironment
    # Export tests deliberately reimport modules; patch the actual function's
    # owner globals so this check also works after that supported isolation.
    monkeypatch.setitem(agent_module.build_agent_graph.__globals__, "load_model_environment", lambda: ModelEnvironment("fixture", "fixture"))
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:8001")
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", "fixture")
    monkeypatch.setattr(agent_module, "resolve_logical_scope", lambda *_: (_ for _ in ()).throw(AssertionError("must not capture")))
    context = EffectiveRunContext(web_access_enabled=False, thread_id=uuid4(), logical_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=1, permission_profile="ask_user", permission_profile_revision=1,
        reviewer_route="human", plugin_scope_ref="ps_" + "a" * 32)
    scope = SimpleNamespace(reference=context.plugin_scope_ref, thread_id=context.thread_id,
        logical_run_id=context.logical_run_id, configurations=(), _plugins=(), roles=(),
        skills=SimpleNamespace(root=tmp_path, discovery_sources=("/skills/",)), catalog=PluginToolCatalog())
    await acquire_fixture_scope(monkeypatch, scope)
    monkeypatch.setattr(agent_module, "resolve_logical_scope", lambda *_: scope)

    @contextlib.asynccontextmanager
    async def open_session(**_):
        yield agent_module.OpenWorkspaceExecution(SimpleNamespace(backend=None), context)

    monkeypatch.setattr(agent_module, "open_workspace_execution", open_session)
    async with agent_module.agent({}, SimpleNamespace(execution_runtime=None)) as inspection:
        inspected_nodes = set(inspection.get_graph().nodes)
        inspected_edges = inspection.get_graph().edges
        inspection_state = inspection.get_output_jsonschema()
    async with agent_module.agent({}, SimpleNamespace(execution_runtime=object())) as executing:
        assert set(executing.get_graph().nodes) == inspected_nodes
        assert executing.get_graph().edges == inspected_edges
        assert executing.get_output_jsonschema() == inspection_state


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
        web_access_enabled=False,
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
        plugin_scope_ref="ps_" + "1" * 32,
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
    snapshot = SimpleNamespace(root=Path("run-snapshots/fixture"),
        discovery_sources=("/skills/", "/skills/.plugin-sources/plugin-0123456789abcdef/"))
    scope = SimpleNamespace(reference=effective_run_context.plugin_scope_ref, thread_id=effective_run_context.thread_id,
        logical_run_id=effective_run_context.logical_run_id,
        catalog=PluginToolCatalog(), skills=snapshot, _plugins=(), configurations=(), roles=())
    await acquire_fixture_scope(monkeypatch, scope)
    monkeypatch.setattr(agent_module, "resolve_logical_scope", lambda ref, thread: scope)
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
    assert calls[0].pop("skills_sources") is snapshot.discovery_sources
    assert calls[0].pop("attachment_backend").scope.thread_id == effective_run_context.thread_id
    assert calls[0].pop("attachment_middleware").scope.workspace_id == effective_run_context.workspace_id
    assert calls == [
        {
            "backend": backend,
            "workspace_session": session,
            "effective_run_context": effective_run_context,
            "plugin_catalog": PluginToolCatalog(),
            "plugin_roles": (),
        }
    ]


def test_assembly_passes_frozen_sources_to_official_skill_slot():
    import logging
    from app.agent.params import assemble_agent_params
    from app.agent.params.model import ModelEnvironment
    sources = ("/skills/", "/skills/.plugin-sources/plugin-0123456789abcdef/")
    params = assemble_agent_params(model_environment=ModelEnvironment("fixture", "fixture"),
        logger=logging.getLogger("test"), skills_sources=sources)
    assert params["skills"] == list(sources)
    assert params["middleware"][0].sources == list(sources)
    defaults = assemble_agent_params(model_environment=ModelEnvironment("fixture", "fixture"),
        logger=logging.getLogger("test"))
    assert defaults["skills"] == ["/skills/"]
    assert defaults["middleware"][0].sources == ["/skills/"]
