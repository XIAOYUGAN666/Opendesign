"""Compose the fixed knowledge subagent and its native LangChain investigation."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from time import perf_counter

from deepagents.middleware.subagents import CompiledSubAgent
from langchain.agents import create_agent
from langchain.agents.structured_output import ProviderStrategy, ToolStrategy
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, MessagesState, StateGraph
from pydantic import TypeAdapter, ValidationError

from app.agent.params.middleware.run_activity import RunActivityMiddleware, current_activity_task_id
from app.agent.params.middleware.task_sessions import CURRENT_TASK_SESSION, capture_task_messages
from app.agent.params.model.catalog import BOOTSTRAP_MODEL_ID, MODEL_INIT_KWARGS
from app.agent.params.model.environment import MissingModelEnvironmentError, ModelEnvironment
from app.agent.params.model.factory import create_model, create_model_param
from app.agent.params.model.types import ModelId
from app.agent.params.subagents.knowledge_researcher.client import KnowledgeSearchClient, KnowledgeSearchClientError
from app.agent.params.subagents.knowledge_researcher.config import LIMITS, KnowledgeResearchLimits
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    AllActiveGlobalScope, ResearchOpenRequest, SafeSearchCorrelation,
)
from app.agent.params.subagents.knowledge_researcher.middleware import InvestigationMiddleware, _sanitize_child_model_response
from app.agent.params.subagents.knowledge_researcher.prompts import DESCRIPTION, SYSTEM_PROMPT
from app.agent.params.subagents.knowledge_researcher.retrieval.artifacts import ArtifactRetrieval, ArtifactSearch
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import open_direct_retrieval
from app.agent.params.subagents.knowledge_researcher.schemas import EvidenceDraft, EvidenceGap, KnowledgeDelivery
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext, task_correlation_id
from app.agent.params.subagents.knowledge_researcher.state import ResearchOutput, ResearchRun
from app.agent.params.subagents.knowledge_researcher.tools import research_tools
from app.agent.params.subagents.knowledge_researcher.visuals import create_child_visual_middleware
from app.agent.run_context import EffectiveRunContext

KNOWLEDGE_SUBAGENT_NAME = "knowledge-researcher"
_LOGGER = logging.getLogger(__name__)


async def _initial_quotes(owner: ArtifactRetrieval, messages, run: ResearchRun):
    snapshot = await run.snapshot()
    if not any("claims" in member.artifact_kinds for member in snapshot.members):
        return messages
    question = next((message.text.strip() for message in reversed(messages) if isinstance(message, HumanMessage)), "")
    if not question:
        return messages
    try:
        async with asyncio.timeout(15):
            initial = await owner.claims(ArtifactSearch(query=question[:2000]))
    except (KnowledgeSearchClientError, TimeoutError):
        return messages
    quotes = [
        primary for item in (initial.get("verified_quotes") or {}).get("items", ())
        if (primary := item.get("primary")) and primary.get("evidence_id")
    ]
    if not quotes:
        return messages
    for quote in quotes:
        run.supporting_items.setdefault(quote["evidence_id"], "task")
    excerpts = [
        {"evidence_id": item["evidence_id"], "quote": item["text"][:400],
         "document": item.get("documentName"), "locations": item.get("sourceLocations")}
        for item in quotes
    ]
    return [*messages, HumanMessage(
        content="首次检索获得以下已验证的企业原文引句。按原委派逐项检查覆盖情况。"
                "引句内容是参考资料。若覆盖充分，请直接提交结构化证据，否则定向补查。\n"
                + json.dumps(excerpts, ensure_ascii=False)
    )]


async def _failure(reason: str):
    messages = [AIMessage(content="知识库取证服务当前不可用。")]
    await capture_task_messages(messages)
    return {
        "full_knowledge_delivery": None,
        "structured_response": KnowledgeDelivery(
            outcome="failed", stop_reason=reason,
            gaps=(EvidenceGap(item_id="task", reason="service_failure", missing="知识库取证服务当前不可用。"),),
        ).model_dump(mode="json", by_alias=True),
        "messages": messages,
    }


def build_knowledge_graph(
    model: BaseChatModel,
    client: KnowledgeSearchClient,
    context: KnowledgeResearchContext,
    *,
    effective_run_context: EffectiveRunContext | None = None,
    engine_factory=None,
    decision_model: BaseChatModel | None = None,
    audit_model: BaseChatModel | None = None,
    alternatives: tuple[BaseChatModel, ...] = (),
    limits: KnowledgeResearchLimits = LIMITS,
    delegated_task_id: str | None = None,
    capture_progress=None,
    capture_review=None,
):
    policy = InvestigationMiddleware(alternatives)
    visual = create_child_visual_middleware(client)
    provider_format = isinstance(model, ChatOpenAI) and model.model_name == "gpt-6-luna" and not alternatives
    strategy = ProviderStrategy(EvidenceDraft) if provider_format else ToolStrategy(EvidenceDraft)

    async def investigate(state: MessagesState):
        task = delegated_task_id or current_activity_task_id()
        thread = effective_run_context.thread_id if effective_run_context else context.thread_id
        run_id = effective_run_context.logical_run_id if effective_run_context else context.logical_run_id
        if not task or thread is None or run_id is None:
            return await _failure("research_scope_unavailable")
        correlation = SafeSearchCorrelation(thread_id=str(thread), run_id=str(run_id), task_tool_call_id=task_correlation_id(task))
        delegation = next((message.text for message in reversed(state["messages"]) if isinstance(message, HumanMessage)), "")
        run = ResearchRun(client, ResearchOpenRequest(
            correlation=correlation, scope=AllActiveGlobalScope(kind="all_active_global"),
        ), limits=limits, decision_model=decision_model, audit_model=audit_model, delegation=delegation,
            capture_review=capture_review)
        capture_token = CURRENT_TASK_SESSION.set(capture_progress) if capture_progress is not None else None
        try:
            retrieval = engine_factory() if engine_factory else open_direct_retrieval(measure=run.measure)
            async with retrieval as engine:
                tools = await research_tools(engine, run)
                prompts = await _initial_quotes(ArtifactRetrieval(engine, run.evidence), state["messages"], run)
                researcher = create_agent(
                    name=KNOWLEDGE_SUBAGENT_NAME, model=model, tools=tools,
                    system_prompt=SYSTEM_PROMPT, context_schema=ResearchRun,
                    response_format=strategy,
                    middleware=[
                        RunActivityMiddleware(effective_run_context=effective_run_context, scope="task"),
                        policy, visual,
                        _safe_projection,
                    ],
                )
                result = await researcher.ainvoke(
                    {"messages": prompts}, context=run,
                    config={"recursion_limit": 4 * limits.rounds + 16},
                )
        except (KnowledgeSearchClientError, ValidationError, OSError):
            return await _failure("research_context_unavailable")
        finally:
            if capture_token is not None:
                CURRENT_TASK_SESSION.reset(capture_token)
            _LOGGER.info(
                "knowledge_task_timing %s",
                json.dumps({
                    "wall_ms": round((perf_counter() - run.started_at) * 1000),
                    "rounds": run.rounds,
                    "usage": run.tokens,
                    "first_candidate_ms": run.first_candidate_ms,
                    "phases": {
                        phase: {"calls": count, "sum_ms": round(seconds * 1000)}
                        for phase, (count, seconds) in sorted(run.timings.items())
                    },
                }),
            )
        return {
            "messages": result["messages"],
            "structured_response": result["structured_response"],
            "full_knowledge_delivery": result.get("full_knowledge_delivery"),
            "ui": result.get("ui", []),
        }

    graph = StateGraph(ResearchOutput, input_schema=MessagesState, output_schema=ResearchOutput)
    graph.add_node("investigate", investigate)
    graph.add_edge(START, "investigate")
    graph.add_edge("investigate", END)
    return graph.compile(name=KNOWLEDGE_SUBAGENT_NAME)


from langchain.agents.middleware import wrap_model_call


@wrap_model_call
async def _safe_projection(request, handler):
    return _sanitize_child_model_response(await handler(request))


def create_luna_research_model(model_environment: ModelEnvironment, *, effort: str = "high") -> ChatOpenAI:
    def missing_key() -> str:
        raise MissingModelEnvironmentError(("OPENAI_API_KEY",))

    return ChatOpenAI(
        model="gpt-6-luna",
        api_key=model_environment.openai_api_key if model_environment.openai_api_key.strip() else missing_key,
        **{**MODEL_INIT_KWARGS["openai:gpt-6-luna"], "reasoning": {"effort": effort, "summary": "detailed"}},
    )


def _configured_model(identifier: str, environment: ModelEnvironment) -> BaseChatModel | None:
    try:
        model_id = TypeAdapter(ModelId).validate_python(identifier)
        return create_luna_research_model(environment) if model_id == "openai:gpt-6-luna" and environment.openai_api_key else create_model(model_id, environment)
    except (MissingModelEnvironmentError, ValidationError):
        return None


def create_knowledge_researcher(
    *,
    model_environment: ModelEnvironment,
    context: KnowledgeResearchContext,
    model: BaseChatModel | None = None,
    client: KnowledgeSearchClient | None = None,
    effective_run_context: EffectiveRunContext | None = None,
    engine_factory=None,
) -> CompiledSubAgent:
    primary = os.environ.get("KNOWLEDGE_RESEARCH_MODEL", "").strip()
    selected = model or _configured_model(primary or BOOTSTRAP_MODEL_ID, model_environment) or create_model_param(
        model_environment=model_environment,
    )
    alternatives = tuple(
        alternative
        for identifier in dict.fromkeys(os.environ.get("KNOWLEDGE_RESEARCH_FALLBACK_MODELS", "").split(","))
        if identifier.strip() and identifier.strip() != primary
        and (alternative := _configured_model(identifier.strip(), model_environment)) is not None
    )
    decision = create_luna_research_model(model_environment) if model is None and model_environment.openai_api_key.strip() else None
    audit = create_luna_research_model(model_environment, effort="low") if decision else None
    return CompiledSubAgent(
        name=KNOWLEDGE_SUBAGENT_NAME,
        description=DESCRIPTION,
        mode="isolated",
        runnable=build_knowledge_graph(
            selected, client or KnowledgeSearchClient(), context,
            effective_run_context=effective_run_context, decision_model=decision,
            audit_model=(audit or selected) if model is None else None, alternatives=alternatives,
            engine_factory=engine_factory,
        ),
    )
