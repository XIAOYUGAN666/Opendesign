from __future__ import annotations

from collections.abc import Sequence
import logging
from typing import TYPE_CHECKING

from langchain.agents.middleware import AgentMiddleware
from src.agent.approvals.factory import create_approval_middleware
from src.agent.approvals.state import ApprovalMiddlewareState
from src.agent.middleware.runtime import create_runtime_tool_selection_middleware

from deepagents.middleware.subagents import (
    GENERAL_PURPOSE_SUBAGENT,
    CompiledSubAgent,
    SubAgent,
)

from src.agent.middleware.run_activity import RunActivityMiddleware
from src.agent.middleware.tool_media import ToolMediaMiddleware
from src.agent.middleware.file_change import FileChangeMiddleware
from src.agent.models.environment import ModelEnvironment
from src.agent.subagents.knowledge_researcher.definition import (
    create_knowledge_researcher,
)
from src.agent.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
)
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.plugins.catalog import PluginToolCatalog

if TYPE_CHECKING:
    from src.agent.plugins.admission.catalog import RunPluginCatalog


class _ChildEffectiveContextMiddleware(AgentMiddleware):
    state_schema = ApprovalMiddlewareState

    def __init__(self, effective: EffectiveRunContext | None) -> None:
        self._effective = effective

    async def abefore_agent(self, state, runtime):
        if self._effective is None:
            return None
        return {"effective_run_context": self._effective.storage_value()}


def create_subagents_param(
    *,
    model_environment: ModelEnvironment,
    effective_run_context: EffectiveRunContext | None = None,
    skills_sources: Sequence[str] | None = None,
    plugin_catalog: PluginToolCatalog | RunPluginCatalog | None = None,
    workspace_scope: object | None = None,
    logger: logging.Logger | None = None,
) -> list[SubAgent | CompiledSubAgent]:
    return [
        {
            **GENERAL_PURPOSE_SUBAGENT,
            "middleware": [
                _ChildEffectiveContextMiddleware(effective_run_context),
                create_runtime_tool_selection_middleware(effective_run_context),
                create_approval_middleware(
                    registry_service=plugin_catalog,
                    model_environment=model_environment,
                    logger=logger or logging.getLogger(__name__),
                    workspace_scope=workspace_scope,
                ),
                RunActivityMiddleware(
                    effective_run_context=effective_run_context, scope="task", plugin_catalog=plugin_catalog
                ),
                FileChangeMiddleware(),
                ToolMediaMiddleware(model_environment),
            ],
            "skills": list(skills_sources or []),
        },
        create_knowledge_researcher(
            model_environment=model_environment,
            context=KnowledgeResearchContext(),
            effective_run_context=effective_run_context,
        ),
    ]
