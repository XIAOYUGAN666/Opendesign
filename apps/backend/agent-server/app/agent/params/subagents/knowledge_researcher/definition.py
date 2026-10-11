from __future__ import annotations

from deepagents.middleware.subagents import CompiledSubAgent
from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain_openai import ChatOpenAI
from langchain_core.language_models.chat_models import BaseChatModel

from app.agent.params.model.catalog import MODEL_INIT_KWARGS
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.client import KnowledgeSearchClient
from app.agent.params.subagents.knowledge_researcher.middleware import (
    create_knowledge_middleware,
)
from app.agent.params.subagents.knowledge_researcher.prompts import DESCRIPTION, SYSTEM_PROMPT
from app.agent.params.subagents.knowledge_researcher.schemas import KnowledgeResearchDraft
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext
from app.agent.params.subagents.knowledge_researcher.tools import SearchClient, create_search_knowledge_tool
from app.agent.params.subagents.knowledge_researcher.visuals import private_visual_invocation

KNOWLEDGE_SUBAGENT_NAME = "knowledge-researcher"


def create_luna_research_model(model_environment: ModelEnvironment) -> ChatOpenAI:
    """Use the official Responses transport required for Luna reasoning + tools."""
    return ChatOpenAI(
        model="gpt-5.6-luna",
        api_key=model_environment.openai_api_key,
        use_responses_api=True,
        reasoning_effort="low",
        **MODEL_INIT_KWARGS["openai:gpt-5.6-luna"],
    )


def create_knowledge_researcher(
    *, model_environment: ModelEnvironment, context: KnowledgeResearchContext,
    model: BaseChatModel | None = None, client: SearchClient | None = None,
) -> CompiledSubAgent:
    """Compile a child without constructor-time API, Qdrant or provider calls.

    Production registration remains gated on the real retrieval/Luna checks.
    """
    model = model if model is not None else create_luna_research_model(model_environment)
    client = client if client is not None else KnowledgeSearchClient()
    search_tool, visual_cache = create_search_knowledge_tool(client=client, context=context)
    name = KNOWLEDGE_SUBAGENT_NAME
    runnable = create_agent(
        name=name,
        model=model,
        tools=[search_tool],
        system_prompt=SYSTEM_PROMPT,
        middleware=create_knowledge_middleware(visual_cache),
        response_format=ToolStrategy(KnowledgeResearchDraft),
    )
    return CompiledSubAgent(
        name=name,
        description=DESCRIPTION,
        runnable=private_visual_invocation(runnable, visual_cache),
    )
