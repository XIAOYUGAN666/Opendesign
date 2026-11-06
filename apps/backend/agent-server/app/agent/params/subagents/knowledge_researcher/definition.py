from __future__ import annotations

from deepagents.middleware.subagents import CompiledSubAgent
from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI

from app.agent.params.middleware.run_activity import RunActivityMiddleware
from app.agent.params.model.catalog import MODEL_INIT_KWARGS
from app.agent.params.model.environment import MissingModelEnvironmentError, ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.client import KnowledgeSearchClient
from app.agent.params.subagents.knowledge_researcher.middleware import (
    create_knowledge_middleware,
)
from app.agent.params.subagents.knowledge_researcher.prompts import (
    DESCRIPTION,
    SYSTEM_PROMPT,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
)
from app.agent.params.subagents.knowledge_researcher.tools import (
    SearchClient,
    create_search_knowledge_tool,
)
from app.agent.run_context import EffectiveRunContext

KNOWLEDGE_SUBAGENT_NAME = "knowledge-researcher"


def create_luna_research_model(model_environment: ModelEnvironment) -> ChatOpenAI:
    """Use the official Responses transport required for Luna reasoning + tools."""
    def missing_openai_key() -> str:
        raise MissingModelEnvironmentError(("OPENAI_API_KEY",))

    return ChatOpenAI(
        model="gpt-6-luna",
        api_key=model_environment.openai_api_key if model_environment.openai_api_key.strip() else missing_openai_key,
        **{
            **MODEL_INIT_KWARGS["openai:gpt-6-luna"],
            "reasoning": {"effort": "low", "summary": "detailed"},
        },
    )


def create_knowledge_researcher(
    *,
    model_environment: ModelEnvironment,
    context: KnowledgeResearchContext,
    model: BaseChatModel | None = None,
    client: SearchClient | None = None,
    effective_run_context: EffectiveRunContext | None = None,
) -> CompiledSubAgent:
    """Use a native graph with only the authorized retrieval tool.

    Declarative SubAgent adds filesystem tools in Deep Agents 0.7.18;
    this business scope must not inherit those capabilities.
    Production registration remains gated on the real retrieval/Luna checks.
    """
    model = (
        model if model is not None else create_luna_research_model(model_environment)
    )
    client = client if client is not None else KnowledgeSearchClient()
    runnable = create_agent(
        name=KNOWLEDGE_SUBAGENT_NAME,
        model=model,
        tools=[create_search_knowledge_tool(client=client, context=context)],
        system_prompt=SYSTEM_PROMPT,
        middleware=[
            RunActivityMiddleware(
                effective_run_context=effective_run_context, scope="task"
            ),
            *create_knowledge_middleware(),
        ],
    )
    return CompiledSubAgent(
        name=KNOWLEDGE_SUBAGENT_NAME, description=DESCRIPTION, runnable=runnable
    )
