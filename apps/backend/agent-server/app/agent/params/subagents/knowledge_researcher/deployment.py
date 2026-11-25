"""Expose the existing research graph as a same-deployment background role."""

import os
from contextlib import asynccontextmanager

from langchain_openai import ChatOpenAI
from langgraph_sdk.runtime import ServerRuntime

from app.agent.params.model import create_model_param, load_model_environment
from app.agent.params.model.factory import create_model
from app.agent.plugin_runtime.subagents.definition import PluginRole
from app.agent.plugin_runtime.subagents.graph import authorized_task
from app.agent.plugin_runtime.subagents.snapshot import AdmittedRole
from app.agent.plugin_runtime.subagents.tasks import TaskRepository

from app.agent.params.subagents.knowledge_researcher.client import KnowledgeSearchClient
from app.agent.params.subagents.knowledge_researcher.definition import (
    KNOWLEDGE_SUBAGENT_NAME, build_knowledge_graph, create_luna_research_model,
)
from app.agent.params.subagents.knowledge_researcher.prompts import DESCRIPTION, SYSTEM_PROMPT
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext


def knowledge_role() -> AdmittedRole:
    model = os.environ.get("KNOWLEDGE_RESEARCH_MODEL", "").strip() or "inherit"
    return AdmittedRole(None, None, None, PluginRole(
        name=KNOWLEDGE_SUBAGENT_NAME, description=DESCRIPTION, instructions=SYSTEM_PROMPT,
        model=model, reasoning_effort="high" if model == "openai:gpt-6-luna" else None,
        tools=(),
    ))


@asynccontextmanager
async def knowledge_subagent(config, runtime: ServerRuntime):
    environment = load_model_environment()
    if runtime.execution_runtime is None:
        yield build_knowledge_graph(
            create_model_param(model_environment=environment), KnowledgeSearchClient(), KnowledgeResearchContext(),
        )
        return
    task = await authorized_task(config, runtime)
    if task.role_id != KNOWLEDGE_SUBAGENT_NAME:
        raise PermissionError("subagentUnavailable")
    model = create_model(task.model, environment)
    if task.reasoning_effort:
        if isinstance(model, ChatOpenAI):
            model = model.model_copy(update={"reasoning": {
                "effort": task.reasoning_effort, **({"summary": "detailed"} if task.reasoning_effort != "none" else {}),
            }})
        else:
            model = model.model_copy(update={"reasoning_effort": task.reasoning_effort})
    context = KnowledgeResearchContext(
        thread_id=task.parent_thread_id, logical_run_id=task.parent_run_id, workspace_id=task.workspace_id,
    )
    decision = create_luna_research_model(environment) if environment.openai_api_key.strip() else None
    audit = create_luna_research_model(environment, effort="low") if decision else model
    repository = TaskRepository(runtime.store)
    yield build_knowledge_graph(
        model, KnowledgeSearchClient(), context, delegated_task_id=str(task.id),
        decision_model=decision, audit_model=audit,
        capture_progress=repository.progress_writer(task), capture_review=repository.review_writer(task),
    )
