from __future__ import annotations

import contextlib
import os
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime

from app.agent.composition import build_agent_graph
from app.project_runtime.api_server_client import ApiServerProjectClient
from app.project_runtime.environment import load_project_runtime_environment
from app.project_runtime.resolver import ProjectRuntimeResolver
from app.project_runtime.sandbox.lifecycle import ProjectSandboxLifecycle
from app.project_runtime.sandbox.repository import SandboxStoreRepository
from app.project_runtime.session import ProjectExecutionSession
from app.project_runtime.thread_client import AgentRuntimeThreadClient
from app.project_runtime.workspace.sync import WorkspaceSynchronizer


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
    resolver = ProjectRuntimeResolver(AgentRuntimeThreadClient(environment), api)
    resolved = await resolver.resolve(thread_id)
    lifecycle = ProjectSandboxLifecycle(
        repository=SandboxStoreRepository(runtime.store),
        has_e2b_credential=True,
    )
    session = await ProjectExecutionSession.open(
        api=api,
        lifecycle=lifecycle,
        synchronizer=WorkspaceSynchronizer(api),
        project_id=resolved.binding.project_id,
        thread_id=thread_id,
        run_id=run_id,
        workspace_binding_version=resolved.binding.workspace_binding_version,
    )
    async with session:
        yield session


@contextlib.asynccontextmanager
async def agent(config: RunnableConfig, runtime: ServerRuntime):
    if runtime.execution_runtime is None:
        yield build_agent_graph()
        return
    async with open_project_execution(config=config, runtime=runtime) as session:
        yield build_agent_graph(
            sandbox=session.managed.sandbox,
            project_session=session,
        )
