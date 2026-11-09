from __future__ import annotations

import asyncio
import os
import time
from contextlib import aclosing
from uuid import UUID

from deepagents.middleware.subagents import CompiledSubAgent
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolCallLimitMiddleware
from langchain.agents.structured_output import ToolStrategy
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from pydantic import ValidationError

from app.agent.params.middleware.run_activity import (
    RunActivityMiddleware,
    current_activity_attachment_ids,
    current_activity_task_id,
)
from app.agent.params.model.catalog import MODEL_INIT_KWARGS
from app.agent.params.model.environment import MissingModelEnvironmentError, ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClient,
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    EvidenceLocator,
    EvidenceValidity,
    ImageQueryReference,
    ResearchOpenRequest,
    ResearchValidateRequest,
    SafeSearchCorrelation,
)
from app.agent.params.subagents.knowledge_researcher.finalize import (
    finalize_context,
    locator_key,
)
from app.agent.params.subagents.knowledge_researcher.middleware import sanitize_research_model
from app.agent.params.subagents.knowledge_researcher.prompts import (
    DESCRIPTION,
    SYSTEM_PROMPT,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
    task_correlation_id,
)
from app.agent.params.subagents.knowledge_researcher.schemas import EvidenceQuote, KnowledgeDraft
from app.agent.params.subagents.knowledge_researcher.state import (
    ResearchOutput,
    ResearchState,
    ResearchToolContext,
)
from app.agent.params.subagents.knowledge_researcher.tools import create_research_tools
from app.agent.params.subagents.knowledge_researcher.visuals import create_child_visual_middleware
from app.agent.run_context import EffectiveRunContext
from app.attachments.client import AttachmentClient, AttachmentError
from app.attachments.contracts_generated import AttachmentScope
from app.workspace_runtime.environment import (
    WorkspaceRuntimeConfigurationError,
    load_api_server_environment,
)

KNOWLEDGE_SUBAGENT_NAME = "knowledge-researcher"
_VALIDATION_RESERVE_SECONDS = 15


async def _image_reference(
    effective: EffectiveRunContext | None,
) -> dict[str, object] | None:
    identifiers = current_activity_attachment_ids()
    if effective is None or not identifiers:
        return None
    scope = AttachmentScope(
        thread_id=effective.thread_id,
        workspace_id=effective.workspace_id,
        workspace_binding_version=effective.workspace_binding_version,
    )
    try:
        client = AttachmentClient(load_api_server_environment(os.environ))
    except WorkspaceRuntimeConfigurationError:
        return None
    for identifier in identifiers[:5]:
        try:
            view = await client.metadata(scope, identifier)
        except AttachmentError:
            continue
        if view.status == "referenced" and view.mime_type in {"image/png", "image/jpeg", "image/webp"}:
            return ImageQueryReference.model_validate({
                "attachmentId": str(identifier),
                "scope": scope.model_dump(mode="json", by_alias=True),
            }).model_dump(mode="json", by_alias=True)
    return None


def build_knowledge_graph(
    model: BaseChatModel,
    client: KnowledgeSearchClient,
    context: KnowledgeResearchContext,
    *,
    effective_run_context: EffectiveRunContext | None = None,
) -> CompiledStateGraph:
    researcher = create_agent(
        name=KNOWLEDGE_SUBAGENT_NAME,
        model=model,
        tools=create_research_tools(client),
        system_prompt=SYSTEM_PROMPT,
        context_schema=ResearchToolContext,
        response_format=ToolStrategy(KnowledgeDraft),
        middleware=[
            RunActivityMiddleware(effective_run_context=effective_run_context, scope="task"),
            sanitize_research_model,
            create_child_visual_middleware(client),
            ModelCallLimitMiddleware(run_limit=5, exit_behavior="end"),
            ToolCallLimitMiddleware(run_limit=6, exit_behavior="end"),
        ],
    )

    async def initialize(state: ResearchState) -> dict[str, object]:
        if state.get("context_id"):
            return {}
        task_id = current_activity_task_id()
        thread = effective_run_context.thread_id if effective_run_context else context.thread_id
        run_id = effective_run_context.logical_run_id if effective_run_context else context.logical_run_id
        if not task_id or thread is None or run_id is None:
            return {"stop_reason": "research_scope_unavailable"}
        task_id = task_correlation_id(task_id)
        deadline = time.time() + 180
        try:
            request = ResearchOpenRequest.model_validate({
                "scope": context.scope.model_dump(mode="json", by_alias=True),
                "correlation": {
                    "threadId": str(thread), "runId": str(run_id), "taskToolCallId": task_id,
                },
            })
            async with asyncio.timeout(20):
                opened = await client.open(request)
        except (KnowledgeSearchClientError, TimeoutError, ValidationError):
            return {"stop_reason": "research_context_unavailable"}
        try:
            async with asyncio.timeout(5):
                image = await _image_reference(effective_run_context)
        except TimeoutError:
            image = None
        return {
            "context_id": str(opened.id),
            "correlation": request.correlation.model_dump(mode="json", by_alias=True),
            "deadline": deadline,
            "pass_count": 0,
            "read_set": [],
            "image_reference": image,
        }

    async def research(state: ResearchState) -> dict[str, object]:
        if state.get("stop_reason") or not state.get("context_id"):
            return {}
        correlation = SafeSearchCorrelation.model_validate(state["correlation"])
        image = (
            ImageQueryReference.model_validate(state["image_reference"])
            if state.get("image_reference") else None
        )
        invocation = ResearchToolContext(UUID(state["context_id"]), correlation, image)
        messages = state["messages"]
        if state.get("pass_count"):
            messages = [*messages, HumanMessage(content="核对本轮证据缺口。可精读或遍历已授权资料，再返回结构化结论。")]
        response = {"messages": messages}
        timed_out = False
        try:
            budget = max(0, state["deadline"] - time.time() - _VALIDATION_RESERVE_SECONDS)
            async with asyncio.timeout(budget), aclosing(
                researcher.astream({"messages": messages}, context=invocation, stream_mode="values")
            ) as stream:
                async for snapshot in stream:
                    response = snapshot
        except TimeoutError:
            timed_out = True
        observed = {}
        source_text = []
        visuals = []
        catalog = []
        for message in response["messages"]:
            if not isinstance(message, ToolMessage) or not isinstance(message.artifact, dict):
                continue
            if message.name not in {"search_knowledge", "read_knowledge", "browse_knowledge"}:
                continue
            for item in message.artifact.get("locators", []):
                try:
                    locator = EvidenceLocator.model_validate(item)
                except ValidationError:
                    continue
                observed[locator_key(locator)] = locator.model_dump(mode="json", by_alias=True)
            source_text.extend(message.artifact.get("source_text", []))
            visuals.extend(message.artifact.get("visuals", []))
            if message.name == "browse_knowledge" and "catalog_page" in message.artifact:
                catalog.append(message.artifact["catalog_page"])
        draft = response.get("structured_response")
        if timed_out or not isinstance(draft, KnowledgeDraft):
            # A completed exact read can still be validated when model synthesis
            # stops. Search and catalog previews never supply fallback quotations.
            quotes: list[EvidenceQuote] = []
            citations = {}
            for item in source_text[:64]:
                try:
                    quote = EvidenceQuote.model_validate(item)
                except ValidationError:
                    continue
                key = locator_key(quote.locator)
                if key in observed and key not in citations:
                    citations[key] = quote.locator
                    quotes.append(quote)
                if len(quotes) == 4:
                    break
            reason = "research_timeout" if timed_out else "structured_evidence_missing"
            if quotes:
                draft = KnowledgeDraft(
                    answer="已精读部分资料。以下引文已核对出处，完整结论仍需复核。",
                    citations=tuple(citations.values()), quotes=tuple(quotes), gaps=(reason,),
                )
            elif timed_out:
                return {"stop_reason": reason}
        update: dict[str, object] = {
            "messages": response["messages"],
            "read_set": list(observed.values())[:128],
            "source_text": source_text[:64],
            "visual_references": visuals[:32],
            "catalog_pages": catalog[-4:],
            "pass_count": 2 if timed_out else state.get("pass_count", 0) + 1,
            "structured_response": None,
            "evidence_validity": None,
        }
        if isinstance(draft, KnowledgeDraft):
            update["structured_response"] = draft.model_dump(mode="json", by_alias=True, exclude_none=True)
        if response.get("ui"):
            update["ui"] = response["ui"]
        return update

    async def verify(state: ResearchState) -> dict[str, object]:
        if state.get("stop_reason"):
            return {}
        value = state.get("structured_response")
        if not value:
            return {"gaps": ["structured_evidence_missing"]}
        draft = KnowledgeDraft.model_validate(value)
        catalog_delivery = draft.catalog_only and state.get("catalog_pages") and not draft.citations
        observed = {
            locator_key(EvidenceLocator.model_validate(item)) for item in state.get("read_set", [])
        }
        if not catalog_delivery and (
            not draft.citations or any(locator_key(locator) not in observed for locator in draft.citations)
        ):
            if not draft.citations:
                search_results = [
                    message for message in state["messages"]
                    if isinstance(message, ToolMessage) and message.name == "search_knowledge"
                ]
                if search_results and all(message.status == "error" for message in search_results):
                    return {"stop_reason": "retrieval_unavailable"}
                if search_results and any(
                    isinstance(message.artifact, dict)
                    and message.artifact.get("outcome") == "no_evidence"
                    for message in search_results
                ):
                    return {"gaps": ["no_evidence"]}
            return {"gaps": ["citation_not_verified"]}
        try:
            async with asyncio.timeout(max(0, state["deadline"] - time.time())):
                validity = await client.validate(
                    UUID(state["context_id"]),
                    ResearchValidateRequest(
                        correlation=SafeSearchCorrelation.model_validate(state["correlation"]),
                        evidence=list(draft.citations),
                    ),
                )
        except (KnowledgeSearchClientError, TimeoutError):
            return {"stop_reason": "evidence_unavailable"}
        if validity.status != "valid":
            return {"stop_reason": "evidence_unavailable"}
        return {
            "gaps": list(draft.gaps),
            "evidence_validity": validity.model_dump(mode="json", by_alias=True),
        }

    def route_after_verify(state: ResearchState) -> str:
        if (
            not state.get("stop_reason") and state.get("gaps")
            and state.get("pass_count", 0) < 2 and time.time() < state.get("deadline", 0)
        ):
            return "research"
        return "deliver"

    def deliver(state: ResearchState) -> dict[str, object]:
        validity = EvidenceValidity.model_validate(
            state.get("evidence_validity") or {"status": "unavailable"}
        )
        delivery = finalize_context(state, validity)
        return {
            "messages": [AIMessage(content=delivery.answer)],
            "structured_response": delivery.model_dump(mode="json", by_alias=True, exclude_none=True),
        }

    graph = StateGraph(ResearchState, input_schema=MessagesState, output_schema=ResearchOutput)
    graph.add_node("initialize", initialize)
    graph.add_node("research", research)
    graph.add_node("verify", verify)
    graph.add_node("deliver", deliver)
    graph.add_edge(START, "initialize")
    graph.add_edge("initialize", "research")
    graph.add_edge("research", "verify")
    graph.add_conditional_edges("verify", route_after_verify, {"research": "research", "deliver": "deliver"})
    graph.add_edge("deliver", END)
    return graph.compile(name=KNOWLEDGE_SUBAGENT_NAME)


def create_luna_research_model(model_environment: ModelEnvironment) -> ChatOpenAI:
    """Use the official Responses transport required for Luna reasoning + tools."""
    def missing_openai_key() -> str:
        raise MissingModelEnvironmentError(("OPENAI_API_KEY",))

    return ChatOpenAI(
        model="gpt-6-luna",
        api_key=model_environment.openai_api_key if model_environment.openai_api_key.strip() else missing_openai_key,
        **{
            **MODEL_INIT_KWARGS["openai:gpt-6-luna"],
            "reasoning": {"effort": "medium", "summary": "detailed"},
        },
    )


def create_knowledge_researcher(
    *,
    model_environment: ModelEnvironment,
    context: KnowledgeResearchContext,
    model: BaseChatModel | None = None,
    client: KnowledgeSearchClient | None = None,
    effective_run_context: EffectiveRunContext | None = None,
) -> CompiledSubAgent:
    """Build the business-owned research graph as a native CompiledSubAgent."""
    model = (
        model if model is not None else create_luna_research_model(model_environment)
    )
    client = client if client is not None else KnowledgeSearchClient()
    runnable = build_knowledge_graph(
        model, client, context, effective_run_context=effective_run_context,
    )
    return CompiledSubAgent(
        name=KNOWLEDGE_SUBAGENT_NAME, description=DESCRIPTION, runnable=runnable
    )
