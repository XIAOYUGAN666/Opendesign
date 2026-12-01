from __future__ import annotations

from src.agent.plugins.run_scope import PLUGIN_SCOPE_KEY, resolve_logical_scope, borrow_logical_catalog

import asyncio
import contextlib
import os
from dataclasses import dataclass
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime

from src.agent.approvals.state_client import ApprovalStateClient
from src.agent.graphs.composition import build_agent_graph
from src.agent.runtime.inspection import get_inspection_graph
from src.agent.subagents.collaboration.tasks import TaskRepository
from src.agent.runtime.run_context import EffectiveRunContext, reviewer_route_for_profile
from src.agent.permission_profile.composition import (
    get_application_permission_profile_composition,
)
from src.agent.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
)
from src.agent.workspace.api_server_client import ApiServerWorkspaceClient
from src.agent.workspace.approval_resume import ApprovalResumeResolver
from src.agent.workspace.environment import (
    load_api_server_environment,
    load_permission_profile_control_environment,
    load_workspace_control_environment,
)
from src.agent.workspace.resolver import WorkspaceRuntimeResolver
from src.agent.workspace.sandbox.lifecycle import WorkspaceSandboxLifecycle
from src.agent.workspace.sandbox.lifecycle import network_mode_for_profile
from src.agent.workspace.sandbox.repository import SandboxStoreRepository
from src.agent.workspace.session import (
    WorkspaceExecutionSession,
)
from src.agent.workspace.workspace_draft import DraftReference
from src.agent.workspace.thread_client import AgentRuntimeThreadClient
from src.agent.workspace.filesystem.sync import WorkspaceSynchronizer
from src.agent.workspace.lazy_backend import WorkspaceRunScope
from src.agent.workspace.timing import RuntimeTiming
from src.agent.subagents.collaboration.model import supports_collaboration_model
from src.agent.attachments.client import AttachmentClient
from src.agent.attachments.contracts_generated import AttachmentScope
from src.agent.attachments.sandbox_inputs import AttachmentSandboxInputs
from src.agent.attachments.backend import AttachmentBackend
from src.agent.attachments.middleware import AttachmentMiddleware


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
    scope = resolve_logical_scope(config.get("configurable", {}).get(PLUGIN_SCOPE_KEY), thread_id)
    api = ApiServerWorkspaceClient(api_environment)
    pending = await ApprovalStateClient(permission_environment).read_pending(thread_id)
    resolver = WorkspaceRuntimeResolver(
        AgentRuntimeThreadClient(control_environment), api
    )
    repository = SandboxStoreRepository(runtime.store)
    synchronizer = WorkspaceSynchronizer(api)
    if pending is None or pending.effective_run_context.logical_run_id != scope.logical_run_id:
        profile = scope.permission_profile
        if profile is None:
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")
        resolved = await resolver.resolve(thread_id)
        effective_run_context = EffectiveRunContext(
            thread_id=thread_id,
            logical_run_id=scope.logical_run_id,
            plugin_scope_ref=scope.reference,
            web_access_enabled=scope.web_access_enabled,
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
                logical_run_id=effective_run_context.logical_run_id,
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
        if (
            effective_run_context.plugin_scope_ref != scope.reference
            or effective_run_context.web_access_enabled != scope.web_access_enabled
        ):
            from src.agent.plugins.errors import PluginRuntimeError
            raise PluginRuntimeError("scopeUnavailable")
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
        # Only inert topology is shared. The official Server copies it with
        # each request's Store/checkpointer; execution remains task-scoped.
        yield await get_inspection_graph(build_agent_graph)
        return
    async with open_workspace_execution(config=config, runtime=runtime) as execution:
        context = execution.effective_run_context
        attachment_scope = AttachmentScope(
            workspace_id=context.workspace_id, thread_id=context.thread_id,
            workspace_binding_version=context.workspace_binding_version,
        )
        attachment_client = AttachmentClient(load_api_server_environment(os.environ))
        execution.session.attachment_inputs = AttachmentSandboxInputs(attachment_client, attachment_scope)
        scope = resolve_logical_scope(context.plugin_scope_ref, context.thread_id)
        if scope.logical_run_id != context.logical_run_id:
            from src.agent.plugins.errors import PluginRuntimeError
            raise PluginRuntimeError("scopeUnavailable")
        # Physical factory exit is not logical completion: HITL checkpoints
        # retain this scope. T20 settles official acceptance/terminal facts.
        journal = TaskRepository.configured(runtime.store) if TaskRepository.is_configured() else None
        supports_collaboration = False
        if journal is not None:
            model = scope.runtime_context.model if scope.runtime_context is not None else None
            supports_collaboration = supports_collaboration_model(model)
            root = await journal.register_team(context.thread_id, context.workspace_id, context.workspace_binding_version)
            physical_run_id = _run_identifiers(config)[1]
            await journal.track_root_run(
                root, context.logical_run_id, physical_run_id, steerable=supports_collaboration,
            )
        async with borrow_logical_catalog(scope) as plugin_catalog:
            yield await asyncio.to_thread(
                    build_agent_graph,
                    backend=execution.session.backend,
                    workspace_session=execution.session,
                    effective_run_context=execution.effective_run_context,
                    plugin_catalog=plugin_catalog,
                    plugin_roles=scope.roles,
                    **({"root_pause_repository": journal} if journal is not None else {}),
                    **({"collaboration_repository": journal} if journal is not None and supports_collaboration else {}),
                    skills_root=scope.skills.root,
                    skills_sources=scope.skills.discovery_sources,
                    attachment_backend=AttachmentBackend(attachment_client, attachment_scope),
                    attachment_middleware=AttachmentMiddleware(attachment_client, attachment_scope),
                )
