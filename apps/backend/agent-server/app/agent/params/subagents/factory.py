from __future__ import annotations

from deepagents.middleware.subagents import CompiledSubAgent

from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.definition import (
    create_knowledge_researcher,
)
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext


def create_subagents_param(*, model_environment: ModelEnvironment) -> list[CompiledSubAgent]:
    return [
        create_knowledge_researcher(
            model_environment=model_environment,
            context=KnowledgeResearchContext(),
        )
    ]
