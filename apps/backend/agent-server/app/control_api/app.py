from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from pathlib import Path

from starlette.applications import Starlette
from starlette.routing import Route
from app.control_api.attachments import routes as attachment_routes
from app.control_api.knowledge_search import routes as knowledge_search_routes

from app.control_api.workspace_runtime import (
    abandon_changeset,
    export_changeset,
    readiness,
    reconcile,
    recover_changeset,
)
from app.control_api.permission_profile import (
    get_application_permission_profile,
    reset_application_permission_profile,
    set_application_permission_profile,
)
from app.security.approval_resume import ApprovalResumeMiddleware
from app.security.run_requests import RunRequestMiddleware
from app.control_api.plugin_management import routes as plugin_management_routes
from app.control_api.thread_execution import routes as thread_execution_routes
from app.control_api.subagents import routes as subagent_routes
from app.agent.plugin_runtime.service import PluginRuntime
from app.agent.plugin_runtime.composition import get_plugin_runtime_composition
from app.agent.inspection import get_inspection_graph
from app.workspaces.http_client import workspace_http_client_lifespan
from app.agent.params.tools.client import web_tool_client_lifespan
from app.workspace_runtime.sandbox.owner_lock import (
    AgentSandboxOwnerLock,
    AgentSandboxOwnerLockError,
)
from app.workspace_runtime.api_server_client import ApiServerWorkspaceClient
from app.workspace_runtime.environment import (
    WorkspaceRuntimeConfigurationError,
    load_workspace_control_environment,
)
from app.workspace_runtime.sandbox.lifecycle import WorkspaceSandboxLifecycle
from app.workspace_runtime.sandbox.policy import SandboxRetentionPolicy
from app.workspace_runtime.sandbox.reconciler import (
    LangGraphThreadLifecycleReader,
    TaskSandboxReconciler,
)
from app.workspace_runtime.sandbox.repository import (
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
async def _lifespan(app: Starlette) -> AsyncIterator[None]:
    try:
        state_dir = _agent_state_dir(os.environ)
        owner = AgentSandboxOwnerLock.acquire(state_dir)
    except AgentSandboxOwnerLockError as error:
        raise RuntimeError(error.category) from error
    app.state.sandbox_owner = owner
    reconciler_task: asyncio.Task[None] | None = None
    app.state.sandbox_reconciler_task = None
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
                await get_inspection_graph()
                yield
            finally:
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


app = Starlette(
    routes=[
        *plugin_management_routes,
        *thread_execution_routes,
        *subagent_routes,
        *attachment_routes,
        *knowledge_search_routes,
        Route(
            "/application/permission-profile",
            get_application_permission_profile,
            methods=["GET"],
        ),
        Route(
            "/application/permission-profile",
            set_application_permission_profile,
            methods=["PUT"],
        ),
        Route(
            "/application/permission-profile/reset",
            reset_application_permission_profile,
            methods=["POST"],
        ),
        Route("/workspace-runtime/reconcile", reconcile, methods=["POST"]),
        Route(
            "/workspace-runtime/workspaces/{workspace_id}/readiness",
            readiness,
            methods=["GET"],
        ),
        Route(
            "/workspace-runtime/workspaces/{workspace_id}/changesets/{changeset_id}/export",
            export_changeset,
            methods=["GET"],
        ),
        Route(
            "/workspace-runtime/workspaces/{workspace_id}/changesets/{changeset_id}/abandon",
            abandon_changeset,
            methods=["POST"],
        ),
        Route(
            "/workspace-runtime/workspaces/{workspace_id}/changesets/{changeset_id}/recover",
            recover_changeset,
            methods=["POST"],
        ),
    ],
    lifespan=_lifespan,
)
app.add_middleware(ApprovalResumeMiddleware)
app.add_middleware(RunRequestMiddleware)
