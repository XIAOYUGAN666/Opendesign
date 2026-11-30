from __future__ import annotations

import asyncio
import importlib

import pytest
from starlette.applications import Starlette


@pytest.mark.asyncio
@pytest.mark.parametrize("fail", [False, True])
async def test_lifespan_prewarms_before_readiness_and_releases_owner(monkeypatch, tmp_path, fail):
    module = importlib.import_module("src.interfaces.langgraph.lifespan")
    from src.agent.workspace.sandbox.owner_lock import AgentSandboxOwnerLock

    launcher_dir = tmp_path / "apps" / "desktop" / "src-tauri"
    launcher_dir.mkdir(parents=True)
    relative_state_dir = launcher_dir / ".." / ".." / ".." / ".langgraph_api"
    expected_state_dir = (tmp_path / ".langgraph_api").resolve()
    monkeypatch.setenv("AGENT_SERVER_STATE_DIR", str(relative_state_dir))
    monkeypatch.setenv("E2B_API_KEY", "fixture")
    warmed = False
    stopped = asyncio.Event()

    async def prewarm():
        nonlocal warmed
        assert app.state.sandbox_owner is not None
        assert app.state.local_plugin_runtime.layout.state_dir == expected_state_dir
        await asyncio.sleep(0)
        if fail:
            raise RuntimeError("fixture prewarm failure")
        warmed = True

    async def reconcile(_):
        try:
            await asyncio.Event().wait()
        finally:
            stopped.set()

    monkeypatch.setattr(module, "get_inspection_graph", prewarm)
    monkeypatch.setattr(module, "_sandbox_reconciler_loop", reconcile)
    app = Starlette()
    if fail:
        with pytest.raises(RuntimeError, match="fixture prewarm failure"):
            async with module.lifespan(app):
                pytest.fail("startup must fail before readiness")
    else:
        async with module.lifespan(app):
            assert warmed
    assert stopped.is_set()
    assert app.state.sandbox_owner is None
    assert app.state.sandbox_reconciler_task is None
    owner = AgentSandboxOwnerLock.acquire(expected_state_dir)
    owner.release()


@pytest.mark.asyncio
async def test_real_startup_prewarm_needs_no_provider_credentials(monkeypatch, tmp_path):
    module = importlib.import_module("src.interfaces.langgraph.lifespan")
    from src.agent.runtime.inspection import InspectionGraphCache

    get_graph = module.get_inspection_graph
    monkeypatch.setitem(get_graph.__globals__, "_cache", InspectionGraphCache())
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("E2B_API_KEY", raising=False)
    monkeypatch.setenv("AGENT_SERVER_STATE_DIR", str(tmp_path))

    def forbidden():
        pytest.fail("prewarm must not load provider credentials")

    build = get_graph.__globals__["build_agent_graph"]
    monkeypatch.setitem(build.__globals__, "load_model_environment", forbidden)
    app = Starlette()
    async with module.lifespan(app):
        cached = await get_graph()
        assert cached.checkpointer is None and cached.store is None
        assert app.state.sandbox_reconciler_task is None
