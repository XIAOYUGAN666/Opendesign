from __future__ import annotations

import contextlib
import os
from dataclasses import dataclass
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime

from app.agent.composition import build_agent_graph
from app.agent.run_context import EffectiveRunContext, reviewer_route_for_profile
from app.permission_profile.composition import get_application_permission_profile_composition
from app.permission_profile.repository import PermissionProfileError, PermissionProfileRepository
from app.project_runtime.api_server_client import ApiServerProjectClient
from app.project_runtime.environment import load_project_runtime_environment
from app.project_runtime.resolver import ProjectRuntimeResolver
from app.project_runtime.sandbox.lifecycle import ProjectSandboxLifecycle
from app.project_runtime.sandbox.lifecycle import network_mode_for_profile
from app.project_runtime.sandbox.repository import SandboxStoreRepository
from app.project_runtime.session import ProjectExecutionSession
from app.project_runtime.thread_client import AgentRuntimeThreadClient
from app.project_runtime.workspace.sync import WorkspaceSynchronizer


@dataclass(frozen=True, slots=True)
class OpenProjectExecution:
    session: ProjectExecutionSession
    effective_run_context: EffectiveRunContext


def _run_identifiers(config: RunnableConfig) -> tuple[UUID, UUID]:
    configurable = config.get("configurable", {})
    if not isinstance(configurable, dict):
        raise ValueError("Project execution requires a public thread and run identity")
    try:
        return UUID(str(configurable["thread_id"])), UUID(str(configurable["run_id"]))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Project execution requires a public thread and run identity") from error


@contextlib.asynccontextmanager
async def open_project_execution(
    *, config: RunnableConfig, runtime: ServerRuntime
):
    environment = load_project_runtime_environment(os.environ)
    thread_id, run_id = _run_identifiers(config)
    api = ApiServerProjectClient(environment)
    profile_service = get_application_permission_profile_composition().service(
        PermissionProfileRepository(runtime.store)
    )
    profile = await profile_service.get_or_initialize()
    ticket = await get_application_permission_profile_composition().coordinator.admit(
        run_id, profile
    )
    try:
        resolver = ProjectRuntimeResolver(AgentRuntimeThreadClient(environment), api)
        lifecycle = ProjectSandboxLifecycle(
            repository=SandboxStoreRepository(runtime.store),
            has_e2b_credential=True,
        )
        resolved = await resolver.resolve(thread_id)
        session = await ProjectExecutionSession.open(
            api=api,
            lifecycle=lifecycle,
            synchronizer=WorkspaceSynchronizer(api),
            project_id=resolved.binding.project_id,
            thread_id=thread_id,
            run_id=run_id,
            workspace_binding_version=resolved.binding.workspace_binding_version,
            network_mode=network_mode_for_profile(ticket.profile.profile),
            permission_profile_revision=ticket.profile.revision,
        )
        if (
            session.managed.record.network_mode
            != network_mode_for_profile(ticket.profile.profile)
            or session.managed.record.permission_profile_revision
            != ticket.profile.revision
        ):
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
        effective_run_context = EffectiveRunContext(
            thread_id=thread_id,
            logical_run_id=ticket.logical_run_id,
            project_id=resolved.binding.project_id,
            workspace_binding_version=resolved.binding.workspace_binding_version,
            workspace_snapshot_id=session.snapshot.snapshot_id,
            workspace_run_lease_id=session.lease.lease_id,
            sandbox_generation=session.managed.record.generation,
            sandbox_network_mode=session.managed.record.network_mode,
            permission_profile=ticket.profile.profile,
            permission_profile_revision=ticket.profile.revision,
            reviewer_route=reviewer_route_for_profile(ticket.profile.profile),
        )
        async with session:
            yield OpenProjectExecution(
                session=session,
                effective_run_context=effective_run_context,
            )
    finally:
        await get_application_permission_profile_composition().coordinator.release(ticket)


@contextlib.asynccontextmanager
async def agent(config: RunnableConfig, runtime: ServerRuntime):
    if runtime.execution_runtime is None:
        yield build_agent_graph()
        return
    async with open_project_execution(config=config, runtime=runtime) as execution:
        yield build_agent_graph(
            sandbox=execution.session.managed.sandbox,
            project_session=execution.session,
            effective_run_context=execution.effective_run_context,
        )
