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
from src.agent.workspace.sandbox.owner_lock import (
    AgentSandboxOwnerLock,
    AgentSandboxOwnerLockError,
)
from src.agent.workspace.api_server_client import ApiServerWorkspaceClient
from src.agent.workspace.environment import (
    WorkspaceRuntimeConfigurationError,
    load_workspace_control_environment,
)
from src.agent.workspace.sandbox.lifecycle import WorkspaceSandboxLifecycle
from src.agent.workspace.sandbox.policy import SandboxRetentionPolicy
from src.agent.workspace.sandbox.reconciler import (
    LangGraphThreadLifecycleReader,
    TaskSandboxReconciler,
)
from src.agent.workspace.sandbox.repository import (
    PublicSandboxStoreAdapter,
    SandboxStoreRepository,
)
from langgraph_sdk import get_client

_logger = logging.getLogger(__name__)
_SANDBOX_RECONCILE_INTERVAL_SECONDS = 15


def _agent_state_dir(environment: Mapping[str, str]) -> Path:
    configured = environment.get("AGENT_SERVER_STATE_DIR", "").strip()
    try:
        if configured:
            state_dir = Path(configured)
            if not state_dir.is_absolute():
                raise AgentSandboxOwnerLockError("AGENT_SANDBOX_OWNER_UNAVAILABLE")
            # Remove launcher traversal segments before appending plugin paths.
            return state_dir.resolve()
        runtime_state_directory = "".join((".", "langgraph", "_", "api"))
        return Path.cwd() / runtime_state_directory
    except OSError as error:
        raise AgentSandboxOwnerLockError("AGENT_SANDBOX_OWNER_UNAVAILABLE") from error


@asynccontextmanager
async def lifespan(app: Starlette) -> AsyncIterator[None]:
    try:
        state_dir = _agent_state_dir(os.environ)
        owner = AgentSandboxOwnerLock.acquire(state_dir)
    except AgentSandboxOwnerLockError as error:
        raise RuntimeError(error.category) from error
    app.state.sandbox_owner = owner
    reconciler_task: asyncio.Task[None] | None = None
    app.state.sandbox_reconciler_task = None
    collaboration_worker = None
    try:
        local_plugin_runtime = await asyncio.to_thread(PluginRuntime, state_dir)
        app.state.local_plugin_runtime = local_plugin_runtime
        get_plugin_runtime_composition().local_runtime = local_plugin_runtime
        local_plugin_runtime.start()
        async with workspace_http_client_lifespan(), web_tool_client_lifespan():
            try:
                policy = SandboxRetentionPolicy.from_environment(os.environ)
                if os.environ.get("E2B_API_KEY", "").strip():
                    reconciler_task = asyncio.create_task(_sandbox_reconciler_loop(policy))
                app.state.sandbox_reconciler_task = reconciler_task
                if os.environ.get("AGENT_COLLABORATION_V2") == "1":
                    from src.agent.subagents.collaboration.service import child_client

                    async with child_client() as client:
                        journal_path = state_dir / "collaboration.sqlite3"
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
                if reconciler_task is not None:
                    reconciler_task.cancel()
                    try:
                        await reconciler_task
                    except asyncio.CancelledError:
                        pass
                app.state.sandbox_reconciler_task = None
    finally:
        local_plugin_runtime = getattr(app.state, "local_plugin_runtime", None)
        if local_plugin_runtime is not None:
            await local_plugin_runtime.close()
            get_plugin_runtime_composition().local_runtime = None
        owner.release()
        app.state.sandbox_owner = None


async def _sandbox_reconciler_loop(policy: SandboxRetentionPolicy | None) -> None:
    try:
        environment = load_workspace_control_environment(os.environ)
        headers = {
            "authorization": "Bearer "
            + environment.agent_server_runtime_token.get_secret_value()
        }
        api = ApiServerWorkspaceClient(environment)
        async with get_client(url=environment.agent_server_url, headers=headers) as client:
            repository = SandboxStoreRepository(PublicSandboxStoreAdapter(client.store))
            lifecycle = WorkspaceSandboxLifecycle(
                repository=repository,
                has_e2b_credential=bool(os.environ.get("E2B_API_KEY", "").strip()),
                retention_policy=policy,
            )
            reconciler = TaskSandboxReconciler(
                api=api,
                repository=repository,
                lifecycle=lifecycle,
                threads=LangGraphThreadLifecycleReader(client),
                policy=policy,
            )
            while True:
                try:
                    summary = await reconciler.reconcile_once()
                    if summary.disposed or summary.failed:
                        _logger.info(
                            "task sandbox reconciliation: scanned=%d disposed=%d failed=%d",
                            summary.scanned,
                            summary.disposed,
                            summary.failed,
                        )
                except Exception as error:
                    category = getattr(error, "category", "SANDBOX_RECONCILE_UNAVAILABLE")
                    _logger.warning("task sandbox reconciliation deferred: %s", category)
                await asyncio.sleep(_SANDBOX_RECONCILE_INTERVAL_SECONDS)
    except (WorkspaceRuntimeConfigurationError, Exception) as error:
        category = getattr(error, "category", "SANDBOX_RECONCILE_UNAVAILABLE")
        _logger.warning("task sandbox reconciliation stopped: %s", category)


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
