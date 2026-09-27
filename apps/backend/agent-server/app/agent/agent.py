from __future__ import annotations

from app.agent.plugin_runtime.run_scope import plugin_run_scope

import asyncio
import contextlib
import os
from dataclasses import dataclass
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime

from app.agent.approval_state import ApprovalStateClient
from app.agent.composition import build_agent_graph
from app.agent.run_context import EffectiveRunContext, reviewer_route_for_profile
from app.permission_profile.composition import get_application_permission_profile_composition
from app.permission_profile.repository import PermissionProfileError, PermissionProfileRepository
from app.project_runtime.api_server_client import ApiServerProjectClient
from app.project_runtime.approval_resume import ApprovalResumeResolver
from app.project_runtime.environment import (
    load_api_server_environment,
    load_permission_profile_control_environment,
    load_project_control_environment,
)
from app.project_runtime.resolver import ProjectRuntimeResolver
from app.project_runtime.sandbox.lifecycle import ProjectSandboxLifecycle
from app.project_runtime.sandbox.lifecycle import network_mode_for_profile
from app.project_runtime.sandbox.repository import SandboxStoreRepository
from app.project_runtime.session import (
    ProjectExecutionSession,
)
from app.project_runtime.workspace_draft import DraftReference
from app.project_runtime.thread_client import AgentRuntimeThreadClient
from app.project_runtime.workspace.sync import WorkspaceSynchronizer
from app.agent.params.backend.lazy_project import ProjectRunScope
from app.agent.params.skills.registry import get_skill_runtime_registry
from app.project_runtime.timing import RuntimeTiming


@dataclass(frozen=True, slots=True)
class OpenProjectExecution:
    session: object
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
    api_environment = load_api_server_environment(os.environ)
    control_environment = load_project_control_environment(os.environ)
    permission_environment = load_permission_profile_control_environment(os.environ)
    thread_id, run_id = _run_identifiers(config)
    api = ApiServerProjectClient(api_environment)
    pending = await ApprovalStateClient(permission_environment).read_pending(thread_id)
    profile_service = get_application_permission_profile_composition().service(
        PermissionProfileRepository(runtime.store)
    )
    profile = await profile_service.get_or_initialize()
    logical_run_id = (
        pending.effective_run_context.logical_run_id if pending is not None else run_id
    )
    ticket = await get_application_permission_profile_composition().coordinator.admit(
        logical_run_id, profile
    )
    try:
        resolver = ProjectRuntimeResolver(
            AgentRuntimeThreadClient(control_environment), api
        )
        repository = SandboxStoreRepository(runtime.store)
        synchronizer = WorkspaceSynchronizer(api)
        if pending is None:
            resolved = await resolver.resolve(thread_id)
            effective_run_context = EffectiveRunContext(
                thread_id=thread_id,
                logical_run_id=ticket.logical_run_id,
                project_id=resolved.binding.project_id,
                workspace_binding_version=resolved.binding.workspace_binding_version,
                sandbox_network_mode=network_mode_for_profile(ticket.profile.profile),
                permission_profile=ticket.profile.profile,
                permission_profile_revision=ticket.profile.revision,
                reviewer_route=reviewer_route_for_profile(ticket.profile.profile),
            )
            timing = RuntimeTiming(run_id=run_id, thread_id=thread_id)
            timing.mark("run_admitted")

            async def open_task_session() -> ProjectExecutionSession:
                lifecycle = ProjectSandboxLifecycle(
                    repository=repository,
                    has_e2b_credential=bool(os.environ.get("E2B_API_KEY", "").strip()),
                )
                session = await ProjectExecutionSession.open_task(
                    api=api,
                    lifecycle=lifecycle,
                    synchronizer=synchronizer,
                    project_id=resolved.binding.project_id,
                    thread_id=thread_id,
                    run_id=run_id,
                    logical_run_id=ticket.logical_run_id,
                    workspace_binding_version=resolved.binding.workspace_binding_version,
                    network_mode=network_mode_for_profile(ticket.profile.profile),
                    permission_profile_revision=ticket.profile.revision,
                    timing=timing,
                )
                if (
                    session.managed.record.network_mode
                    != network_mode_for_profile(ticket.profile.profile)
                    or session.managed.record.permission_profile_revision
                    != ticket.profile.revision
                ):
                    raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
                return session

            session = ProjectRunScope(open_task_session, timing=timing)
            session.effective_run_context = effective_run_context
            async with session:
                yield OpenProjectExecution(
                    session=session,
                    effective_run_context=effective_run_context,
                )
        else:
            resolution = await ApprovalResumeResolver(
                api=api,
                project_resolver=resolver,
                repository=repository,
            ).resolve(
                thread_id=thread_id,
                pending=pending,
                current_profile=ticket.profile,
            )
            effective_run_context = resolution.effective_run_context
            if resolution.record is not None:
                lifecycle = ProjectSandboxLifecycle(
                    repository=repository,
                    has_e2b_credential=bool(os.environ.get("E2B_API_KEY", "").strip()),
                )
                if resolution.lease is None or resolution.snapshot is None:
                    raise RuntimeError("legacy approval resume contract is incomplete")
                session = await ProjectExecutionSession.reconnect(
                    api=api,
                    lifecycle=lifecycle,
                    synchronizer=synchronizer,
                    lease=resolution.lease,
                    snapshot=resolution.snapshot,
                    record=resolution.record,
                    workspace_binding_version=effective_run_context.workspace_binding_version,
                    expected_network_mode="offline",
                    expected_profile_revision=effective_run_context.permission_profile_revision,
                )
            else:
                timing = RuntimeTiming(run_id=run_id, thread_id=thread_id)
                timing.mark("run_admitted")

                async def open_resumed_task_session() -> ProjectExecutionSession:
                    lifecycle = ProjectSandboxLifecycle(
                        repository=repository,
                        has_e2b_credential=bool(os.environ.get("E2B_API_KEY", "").strip()),
                    )
                    resumed = await ProjectExecutionSession.open_task(
                        api=api,
                        lifecycle=lifecycle,
                        synchronizer=synchronizer,
                        project_id=effective_run_context.project_id,
                        thread_id=thread_id,
                        run_id=run_id,
                        logical_run_id=effective_run_context.logical_run_id,
                        draft_reference=resolution.draft_reference,
                        workspace_binding_version=effective_run_context.workspace_binding_version,
                        network_mode=effective_run_context.sandbox_network_mode,
                        permission_profile_revision=(
                            effective_run_context.permission_profile_revision
                        ),
                        timing=timing,
                    )
                    if (
                        resumed.managed.record.network_mode
                        != effective_run_context.sandbox_network_mode
                        or resumed.managed.record.permission_profile_revision
                        != effective_run_context.permission_profile_revision
                    ):
                        raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
                    return resumed

                async def finalize_pending_draft(reference: DraftReference) -> None:
                    await ProjectExecutionSession.commit_pending_draft(
                        api=api,
                        reference=reference,
                        project_id=effective_run_context.project_id,
                        thread_id=thread_id,
                        run_id=run_id,
                        workspace_binding_version=(
                            effective_run_context.workspace_binding_version
                        ),
                    )

                session = ProjectRunScope(
                    open_resumed_task_session,
                    timing=timing,
                    draft_reference=resolution.draft_reference,
                    draft_finalizer=finalize_pending_draft,
                )
                session.effective_run_context = effective_run_context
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
        skill_snapshot = await asyncio.to_thread(
            get_skill_runtime_registry().make_run_snapshot
        )
        try:
            yield await asyncio.to_thread(
                build_agent_graph, skills_root=skill_snapshot.root
            )
        finally:
            await asyncio.to_thread(skill_snapshot.close)
        return
    async with open_project_execution(config=config, runtime=runtime) as execution:
        async with plugin_run_scope() as plugin_catalog:
            backend = getattr(execution.session, "backend", None)
            if backend is None:
                backend = execution.session.managed.backend
            skill_snapshot = await asyncio.to_thread(
                get_skill_runtime_registry().make_run_snapshot
            )
            try:
                yield await asyncio.to_thread(
                    build_agent_graph,
                    backend=backend,
                    project_session=execution.session,
                    effective_run_context=execution.effective_run_context,
                    plugin_catalog=plugin_catalog,
                    skills_root=skill_snapshot.root,
                )
            finally:
                await asyncio.to_thread(skill_snapshot.close)
