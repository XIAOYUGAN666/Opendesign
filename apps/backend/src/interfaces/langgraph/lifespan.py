from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from pathlib import Path

from starlette.applications import Starlette

from src.agent.plugins.service import PluginRuntime
from src.agent.subagents.collaboration.tasks import TaskRepository
from src.agent.plugins.composition import get_plugin_runtime_composition
from src.agent.runtime.inspection import get_inspection_graph
from src.agent.workspace.http_client import workspace_http_client_lifespan
from src.agent.tools.client import web_tool_client_lifespan
_logger = logging.getLogger(__name__)


def _agent_state_dir(environment: Mapping[str, str]) -> Path:
    configured = environment.get("AGENT_SERVER_STATE_DIR", "").strip()
    try:
        if configured:
            state_dir = Path(configured)
            if not state_dir.is_absolute():
                raise RuntimeError("AGENT_STATE_DIRECTORY_UNAVAILABLE")
            # Remove launcher traversal segments before appending plugin paths.
            return state_dir.resolve()
        runtime_state_directory = "".join((".", "langgraph", "_", "api"))
        return Path.cwd() / runtime_state_directory
    except OSError as error:
        raise RuntimeError("AGENT_STATE_DIRECTORY_UNAVAILABLE") from error


@asynccontextmanager
async def lifespan(app: Starlette) -> AsyncIterator[None]:
    state_dir = _agent_state_dir(os.environ)
    await asyncio.to_thread(state_dir.mkdir, parents=True, exist_ok=True)
    collaboration_worker = None
    try:
        local_plugin_runtime = await asyncio.to_thread(PluginRuntime, state_dir)
        app.state.local_plugin_runtime = local_plugin_runtime
        get_plugin_runtime_composition().local_runtime = local_plugin_runtime
        local_plugin_runtime.start()
        async with workspace_http_client_lifespan(), web_tool_client_lifespan():
            try:
                from src.agent.subagents.collaboration.service import child_client

                journal_path = state_dir / "collaboration.sqlite3"
                async with child_client() as client:
                    journal = TaskRepository(client.store, coordination_path=journal_path)
                    await journal.initialize_coordination()
                TaskRepository.configure(journal_path)
                collaboration_worker = asyncio.create_task(_run_collaboration_reconciler())
                await get_inspection_graph()
                yield
            finally:
                if collaboration_worker is not None:
                    collaboration_worker.cancel()
                    await asyncio.gather(collaboration_worker, return_exceptions=True)
                    TaskRepository.configure(None)
    finally:
        local_plugin_runtime = getattr(app.state, "local_plugin_runtime", None)
        if local_plugin_runtime is not None:
            await local_plugin_runtime.close()
            get_plugin_runtime_composition().local_runtime = None


async def _run_collaboration_reconciler() -> None:
    from src.agent.subagents.collaboration.service import SubagentService, child_client

    async with child_client() as client:
        repository = TaskRepository.configured(client.store)
        if repository is None:
            return
        service = SubagentService(repository, client)
        while True:
            try:
                await service.tick_children()
                await service.tick_roots()
            except asyncio.CancelledError:
                raise
            except Exception as error:
                _logger.warning(
                    "Collaboration reconciliation deferred",
                    extra={"failure": type(error).__name__},
                )
            await asyncio.sleep(0.4)
