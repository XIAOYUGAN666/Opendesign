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
from app.permission_profile.composition import (
    get_application_permission_profile_composition,
)
from app.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
)
from app.workspace_runtime.api_server_client import ApiServerWorkspaceClient
from app.workspace_runtime.approval_resume import ApprovalResumeResolver
from app.workspace_runtime.environment import (
    load_api_server_environment,
    load_permission_profile_control_environment,
    load_workspace_control_environment,
)
from app.workspace_runtime.resolver import WorkspaceRuntimeResolver
from app.workspace_runtime.sandbox.lifecycle import WorkspaceSandboxLifecycle
from app.workspace_runtime.sandbox.lifecycle import network_mode_for_profile
from app.workspace_runtime.sandbox.repository import SandboxStoreRepository
from app.workspace_runtime.session import (
    WorkspaceExecutionSession,
)
from app.workspace_runtime.workspace_draft import DraftReference
from app.workspace_runtime.thread_client import AgentRuntimeThreadClient
from app.workspace_runtime.filesystem.sync import WorkspaceSynchronizer
from app.agent.params.backend.lazy_workspace import WorkspaceRunScope
from app.agent.params.skills.registry import get_skill_runtime_registry
from app.workspace_runtime.timing import RuntimeTiming
from app.attachments.client import AttachmentClient
from app.attachments.contracts_generated import AttachmentScope
from app.attachments.sandbox_inputs import AttachmentSandboxInputs
from app.agent.params.backend.attachments import AttachmentBackend
from app.agent.params.middleware.attachments import AttachmentMiddleware


@dataclass(frozen=True, slots=True)
class OpenWorkspaceExecution:
    session: object
    effective_run_context: EffectiveRunContext


def _run_identifiers(config: RunnableConfig) -> tuple[UUID, UUID]:
    configurable = config.get("configurable", {})
    if not isinstance(configurable, dict):
        raise ValueError("Workspace execution requires a public thread and run identity")
    try:
        return UUID(str(configurable["thread_id"])), UUID(str(configurable["run_id"]))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            "Workspace execution requires a public thread and run identity"
        ) from error


@contextlib.asynccontextmanager
async def open_workspace_execution(*, config: RunnableConfig, runtime: ServerRuntime):
    api_environment = load_api_server_environment(os.environ)
    control_environment = load_workspace_control_environment(os.environ)
    permission_environment = load_permission_profile_control_environment(os.environ)
    thread_id, run_id = _run_identifiers(config)
    api = ApiServerWorkspaceClient(api_environment)
    pending = await ApprovalStateClient(permission_environment).read_pending(thread_id)
    resolver = WorkspaceRuntimeResolver(
        AgentRuntimeThreadClient(control_environment), api
    )
    repository = SandboxStoreRepository(runtime.store)
    synchronizer = WorkspaceSynchronizer(api)
    if pending is None:
        profile = (
            await get_application_permission_profile_composition()
            .service(PermissionProfileRepository(runtime.store))
            .get_or_initialize()
        )
        resolved = await resolver.resolve(thread_id)
        effective_run_context = EffectiveRunContext(
            thread_id=thread_id,
            logical_run_id=run_id,
            workspace_id=resolved.binding.workspace_id,
            workspace_binding_version=resolved.binding.workspace_binding_version,
            sandbox_network_mode=network_mode_for_profile(profile.profile),
            permission_profile=profile.profile,
            permission_profile_revision=profile.revision,
            reviewer_route=reviewer_route_for_profile(profile.profile),
        )
        timing = RuntimeTiming(run_id=run_id, thread_id=thread_id)
        timing.mark("run_admitted")

        async def open_task_session() -> WorkspaceExecutionSession:
            lifecycle = WorkspaceSandboxLifecycle(
                repository=repository,
                has_e2b_credential=bool(os.environ.get("E2B_API_KEY", "").strip()),
            )
            session = await WorkspaceExecutionSession.open_task(
                api=api,
                lifecycle=lifecycle,
                synchronizer=synchronizer,
                workspace_id=resolved.binding.workspace_id,
                thread_id=thread_id,
                run_id=run_id,
                logical_run_id=run_id,
                workspace_binding_version=resolved.binding.workspace_binding_version,
                network_mode=network_mode_for_profile(profile.profile),
                permission_profile_revision=profile.revision,
                timing=timing,
            )
            if (
                session.managed.record.network_mode
                != network_mode_for_profile(profile.profile)
                or session.managed.record.permission_profile_revision
                != profile.revision
            ):
                raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
            return session

        session = WorkspaceRunScope(open_task_session, timing=timing)
        session.effective_run_context = effective_run_context
        async with session:
            yield OpenWorkspaceExecution(
                session=session,
                effective_run_context=effective_run_context,
            )
    else:
        resolution = await ApprovalResumeResolver(
            api=api,
            workspace_resolver=resolver,
        ).resolve(
            thread_id=thread_id,
            pending=pending,
        )
        effective_run_context = resolution.effective_run_context
        timing = RuntimeTiming(run_id=run_id, thread_id=thread_id)
        timing.mark("run_admitted")

        async def open_resumed_task_session() -> WorkspaceExecutionSession:
            lifecycle = WorkspaceSandboxLifecycle(
                repository=repository,
                has_e2b_credential=bool(os.environ.get("E2B_API_KEY", "").strip()),
            )
            resumed = await WorkspaceExecutionSession.open_task(
                api=api,
                lifecycle=lifecycle,
                synchronizer=synchronizer,
                workspace_id=effective_run_context.workspace_id,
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
            await WorkspaceExecutionSession.commit_pending_draft(
                api=api,
                reference=reference,
                workspace_id=effective_run_context.workspace_id,
                thread_id=thread_id,
                run_id=run_id,
                workspace_binding_version=(
                    effective_run_context.workspace_binding_version
                ),
            )

        session = WorkspaceRunScope(
            open_resumed_task_session,
            timing=timing,
            draft_reference=resolution.draft_reference,
            draft_finalizer=finalize_pending_draft,
        )
        session.effective_run_context = effective_run_context
        async with session:
            yield OpenWorkspaceExecution(
                session=session,
                effective_run_context=effective_run_context,
            )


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
    async with open_workspace_execution(config=config, runtime=runtime) as execution:
        context = execution.effective_run_context
        attachment_scope = AttachmentScope(
            workspace_id=context.workspace_id, thread_id=context.thread_id,
            workspace_binding_version=context.workspace_binding_version,
        )
        attachment_client = AttachmentClient(load_api_server_environment(os.environ))
        execution.session.attachment_inputs = AttachmentSandboxInputs(attachment_client, attachment_scope)
        async with plugin_run_scope() as plugin_catalog:
            skill_snapshot = await asyncio.to_thread(
                get_skill_runtime_registry().make_run_snapshot
            )
            try:
                yield await asyncio.to_thread(
                    build_agent_graph,
                    backend=execution.session.backend,
                    workspace_session=execution.session,
                    effective_run_context=execution.effective_run_context,
                    plugin_catalog=plugin_catalog,
                    skills_root=skill_snapshot.root,
                    attachment_backend=AttachmentBackend(attachment_client, attachment_scope),
                    attachment_middleware=AttachmentMiddleware(attachment_client, attachment_scope),
                )
            finally:
                await asyncio.to_thread(skill_snapshot.close)
