from __future__ import annotations

from collections.abc import Sequence

from deepagents.middleware.subagents import (
    GENERAL_PURPOSE_SUBAGENT,
    CompiledSubAgent,
    SubAgent,
)

from app.agent.params.middleware.run_activity import RunActivityMiddleware
from app.agent.params.middleware.tool_media import ToolMediaMiddleware
from app.agent.params.middleware.file_change import FileChangeMiddleware
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.definition import (
    create_knowledge_researcher,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
)
from app.agent.run_context import EffectiveRunContext
from app.agent.plugin_runtime.catalog import PluginToolCatalog


def create_subagents_param(
    *,
    model_environment: ModelEnvironment,
    effective_run_context: EffectiveRunContext | None = None,
    skills_sources: Sequence[str] | None = None,
    plugin_catalog: PluginToolCatalog | None = None,
) -> list[SubAgent | CompiledSubAgent]:
    return [
        {
            **GENERAL_PURPOSE_SUBAGENT,
            "middleware": [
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
