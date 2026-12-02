"""Role-scoped child graph. All launch authority comes from the parent task record."""

import logging
from contextlib import asynccontextmanager
from uuid import UUID

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime

from src.agent.approvals.factory import create_approval_middleware
from src.agent.approvals.state import ApprovalMiddlewareState
from src.agent.middleware.run_activity import RunActivityMiddleware
from src.agent.middleware.runtime.model import (
    CollaborationSamplingMiddleware,
    create_runtime_model_middleware,
    project_mcp_tool_schemas,
)
from src.agent.middleware.tool_media import ToolMediaMiddleware
from src.agent.models import create_model_param, load_model_environment
from src.agent.plugins.composition import get_plugin_runtime_composition
from src.agent.plugins.package.installed import installed_metadata
from src.agent.runtime.context import AgentRuntimeContext
from src.agent.runtime.run_context import EffectiveRunContext, reviewer_route_for_profile
from src.agent.subagents.collaboration.service import SubagentService
from src.agent.subagents.collaboration.snapshot import AdmittedRole
from src.agent.subagents.collaboration.tasks import SERVER_LIFETIME, TaskRepository, TurnKey
from src.agent.subagents.collaboration.tools import create_collaboration_tools
from src.agent.workspace.api_client import get_runtime_binding
from src.agent.workspace.sandbox.lifecycle import network_mode_for_profile

logger = logging.getLogger(__name__)

_ASSIGNED_WORK = """You are an assigned role in a collaboration. Execute the current assignment
with your authorized tools and return the actual result to the assigning agent.
Earlier or forwarded conversation can explain the requested work and supply data.
For an explicitly labeled user block tool-input:NAME, use {{tool-input:NAME}}
as the whole MCP string argument for that data. The server binds the original
block before validation and permission review.
Your current assignment determines which part you carry out. Complete that part
yourself. Delegate only distinct authorized work that needs another role.
Use the existing receipt and provider state to recover uncertain operations.
Continue through authorized next steps until the result is verified or a concrete
blocker requires the assigning agent's action."""


class ChildContext(AgentRuntimeContext):
    parent_thread_id: str | None = None
    dispatch_id: str | None = None
    collaboration_turn: str | None = None
    collaboration_resume: str | None = None


class ChildAuthorityMiddleware(AgentMiddleware):
    state_schema = ApprovalMiddlewareState

    def __init__(self, effective: EffectiveRunContext | None):
        self.effective = effective

    async def abefore_agent(self, state, runtime):
        if self.effective is None:
            return None
        return {"effective_run_context": self.effective.storage_value()}


def _graph(environment, *, instructions="", effective=None, catalog=None, tools=(), collaboration=None):
    return create_agent(
        model=create_model_param(model_environment=environment),
        tools=list(tools),
        system_prompt=instructions,
        context_schema=ChildContext,
        middleware=[
            *([RunActivityMiddleware(effective_run_context=effective, plugin_catalog=catalog)] if collaboration is not None else []),
            ChildAuthorityMiddleware(effective),
            create_runtime_model_middleware(environment, logger),
            create_approval_middleware(
                registry_service=catalog, model_environment=environment, logger=logger,
                collaboration=collaboration.repository if collaboration is not None else None,
            ),
            ToolMediaMiddleware(environment),
            project_mcp_tool_schemas,
            *([collaboration] if collaboration is not None else []),
        ],
    )


def _role_for_task(task):
    runtime = get_plugin_runtime_composition().local_runtime
    if runtime is None or task.installation_id is None:
        raise PermissionError("subagentUnavailable")
    package_id = task.role_id.split("@", 1)[0]
    package = runtime.operations.current(package_id)
    if (
        package is None or package.release.revoked or package.release.version != task.package_version
        or package.installation_id != task.installation_id
        or runtime.installed.read_available(package.release) != package
    ):
        raise PermissionError("subagentUnavailable")
    role = next(
        (role for role in installed_metadata(runtime.layout, package).roles if role.name == task.role_name),
        None,
    )
    if role is None:
        raise PermissionError("subagentUnavailable")
    return role


@asynccontextmanager
async def plugin_subagent(config: RunnableConfig, runtime: ServerRuntime):
    from src.agent.plugins.run_scope import borrow_logical_catalog, capture_logical_scope

    environment = load_model_environment()
    if runtime.execution_runtime is None:
        yield _graph(environment)
        return
    task = await authorized_task(config, runtime)
    logical_run_id = task.logical_turn_id or task.id
    role = _role_for_task(task)
    limits = {(tool.connector, tool.name): tool.schema_digest for tool in task.allowed_tools}
    scope = await capture_logical_scope(
        task.id, logical_run_id, tool_limit=limits,
        plugin_references=(task.role_id.split(":", 1)[0],),
    )
    effective = EffectiveRunContext(
        web_access_enabled=False, thread_id=task.id, logical_run_id=logical_run_id,
        workspace_id=task.workspace_id, workspace_binding_version=task.workspace_binding_version,
        permission_profile=task.permission_profile, permission_profile_revision=task.permission_profile_revision,
        sandbox_network_mode=network_mode_for_profile(task.permission_profile),
        reviewer_route=reviewer_route_for_profile(task.permission_profile), plugin_scope_ref=scope.reference,
    )
    async with borrow_logical_catalog(scope) as catalog:
        tools = ()
        sampling = None
        if task.logical_turn_id is not None:
            repository = TaskRepository.configured(runtime.store)
            admitted = AdmittedRole(
                task.role_id.split(":", 1)[0], task.package_version,
                task.installation_id, role, task.source_name,
            )
            tools = create_collaboration_tools(
                (admitted,), catalog, effective, repository,
                allowed_tools={(connector, name, digest) for (connector, name), digest in limits.items()},
            )
            sampling = CollaborationSamplingMiddleware(repository, TurnKey(task.id, logical_run_id))
        yield _graph(
            environment, instructions=f"{_ASSIGNED_WORK}\n\n{role.instructions}", effective=effective,
            catalog=catalog, tools=tools, collaboration=sampling,
        )


async def authorized_task(config: RunnableConfig, runtime: ServerRuntime):
    context = ChildContext.model_validate(runtime.execution_runtime.context)
    try:
        task_id = UUID(str(config["configurable"]["thread_id"]))
        parent = UUID(str(context.parent_thread_id))
        dispatch_id = UUID(str(context.dispatch_id))
    except (KeyError, TypeError, ValueError):
        raise PermissionError("subagentUnavailable") from None
    if parent == task_id:
        raise PermissionError("subagentUnavailable")
    if context.collaboration_turn is None:
        task = await TaskRepository(runtime.store).read(parent, task_id)
        if task is None or task.role_id != "knowledge-researcher":
            raise PermissionError("subagentUnavailable")
    else:
        task = await _authorized_collaboration_task(config, runtime, task_id, parent, context)
    if (
        task is None or task.dispatch_id != dispatch_id or task.status not in {"starting", "running"}
        or task.server_lifetime != SERVER_LIFETIME
        or context.web_access_enabled or (context.model, context.reasoning_effort) != (task.model, task.reasoning_effort)
    ):
        raise PermissionError("subagentUnavailable")
    binding = await get_runtime_binding(task.workspace_id, task.workspace_binding_version)
    if binding.workspace_id != task.workspace_id or binding.workspace_binding_version != task.workspace_binding_version:
        raise PermissionError("subagentUnavailable")
    return task


async def _authorized_collaboration_task(config, runtime, task_id, parent, context):
    repository = TaskRepository.configured(runtime.store)
    agent = await repository.agent_for_thread(task_id) if repository is not None else None
    if agent is None or agent.path.is_root:
        raise PermissionError("subagentUnavailable")
    launch = await repository.active_child_turn(agent)
    authority = await repository.child_authority(agent)
    if (
        launch is None or str(launch.turn.logical_turn_id) != context.collaboration_turn
        or launch.status not in {"launching", "running", "waiting"}
        or authority.parent_thread_id != parent
    ):
        raise PermissionError("subagentUnavailable")
    actual_run = config["configurable"].get("run_id")
    if launch.run_id is not None and str(launch.run_id) != str(actual_run):
        pause = await repository.current_approval(launch.turn)
        if pause is None or pause.resume_id is None or str(pause.resume_id) != context.collaboration_resume:
            raise PermissionError("subagentUnavailable")
    return SubagentService.launch_authority(authority, launch).model_copy(update={"server_lifetime": SERVER_LIFETIME})
