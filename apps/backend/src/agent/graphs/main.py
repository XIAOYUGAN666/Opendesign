from __future__ import annotations

from src.agent.plugins.run_scope import PLUGIN_SCOPE_KEY, resolve_logical_scope, borrow_logical_catalog

import asyncio
import contextlib
import os
from dataclasses import dataclass
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime

from src.agent.graphs.composition import build_agent_graph
from src.agent.runtime.inspection import get_inspection_graph
from src.agent.subagents.collaboration.tasks import TaskRepository
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.execution.backend import NativeWorkspaceScope
from src.agent.execution.attachments import NativeAttachmentInputs
from src.agent.workspace.thread_binding import ThreadBinding
from src.agent.permission_profile.composition import (
    get_application_permission_profile_composition,
)
from src.agent.permission_profile.repository import (
    PermissionProfileRepository,
)
from src.agent.workspace.api_server_client import ApiServerWorkspaceClient
from src.agent.workspace.environment import (
    load_api_server_environment,
    load_workspace_control_environment,
)
from src.agent.workspace.resolver import WorkspaceRuntimeResolver
from src.agent.workspace.thread_client import AgentRuntimeThreadClient
from src.agent.subagents.collaboration.model import supports_collaboration_model
from src.agent.attachments.client import AttachmentClient
from src.agent.attachments.contracts_generated import AttachmentScope
from src.agent.attachments.backend import AttachmentBackend
from src.agent.attachments.middleware import AttachmentMiddleware


@dataclass(frozen=True, slots=True)
class OpenWorkspaceExecution:
    session: NativeWorkspaceScope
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
    thread_id, _ = _run_identifiers(config)
    scope = resolve_logical_scope(config.get("configurable", {}).get(PLUGIN_SCOPE_KEY), thread_id)
    binding = (await WorkspaceRuntimeResolver(
        AgentRuntimeThreadClient(load_workspace_control_environment(os.environ)),
        ApiServerWorkspaceClient(load_api_server_environment(os.environ)),
    ).resolve(thread_id)).binding
    snapshot = await get_application_permission_profile_composition().service(
        PermissionProfileRepository(runtime.store)
    ).resolve_for_run(thread_id, scope.logical_run_id, ThreadBinding(
        binding.workspace_id, binding.workspace_binding_version,
    ))
    native_resume_context = (
        scope.runtime_context
        if not scope.catalog.scope.allowed_bindings
        and not scope.roles
        and scope.skills.discovery_sources == ("/skills/",)
        else None
    )
    effective = EffectiveRunContext(
        threadId=thread_id, logicalRunId=scope.logical_run_id,
        pluginScopeRef=scope.reference, webAccessEnabled=scope.web_access_enabled,
        workspaceId=snapshot.workspace_id,
        workspaceBindingVersion=snapshot.workspace_binding_version,
        permissionProfile=snapshot.permission_profile,
        permissionProfileRevision=snapshot.permission_profile_revision,
        reviewerRoute=snapshot.reviewer_route, rulesRevision=snapshot.rules_revision,
        nativeResumeContext=native_resume_context,
    )
    yield OpenWorkspaceExecution(NativeWorkspaceScope(effective, snapshot.rules), effective)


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
        execution.session.inputs = NativeAttachmentInputs(attachment_client, attachment_scope, context)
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
