"""Keep knowledge provenance on messages and recheck it at the model boundary."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from pydantic import ValidationError

from src.agent.subagents.knowledge_researcher.client import (
    KnowledgeSearchClient,
    KnowledgeSearchClientError,
)
from src.agent.subagents.knowledge_researcher.contracts_generated import (
    EvidenceLocator,
    ResearchValidateRequest,
    SafeSearchCorrelation,
)
from src.agent.subagents.knowledge_researcher.schemas import (
    KNOWLEDGE_DEPENDENCIES,
    KnowledgeContext,
    KnowledgeDelivery,
    KnowledgeSourceReview,
)
from src.agent.subagents.knowledge_researcher.scope import task_correlation_id

STALE_KNOWLEDGE = "该次知识研究的证据已失效或当前无法复核，请重新研究。"
REVOKED_KNOWLEDGE = "该次知识研究的证据已失效，请重新研究。"
UNCONFIRMED_KNOWLEDGE = "暂时无法复核该次知识研究的证据，确认来源后可重试。"
_COMPACTED_KNOWLEDGE = "本条内容依赖知识库资料。需要该证据时请发起新的研究。"
_MAX_CONTEXTS = 24
_EVIDENCE_CHECK_SECONDS = 25
_DEPENDENCY_CHECK_SECONDS = 30


@dataclass(frozen=True, slots=True)
class DependencyValidation:
    context_ids: dict[str, UUID]
    unavailable: frozenset[str]
    packets: dict[str, KnowledgeContext | KnowledgeDelivery]
    reviews: tuple[KnowledgeSourceReview, ...]


async def validated_context_id(
    client: KnowledgeSearchClient,
    context_id: UUID,
    correlation: SafeSearchCorrelation,
    locators: Sequence[EvidenceLocator],
) -> UUID | None:
    identifier, _ = await _check_context(client, context_id, correlation, locators)
    return identifier


async def _check_context(
    client: KnowledgeSearchClient,
    context_id: UUID,
    correlation: SafeSearchCorrelation,
    locators: Sequence[EvidenceLocator],
) -> tuple[UUID | None, bool]:
    try:
        async with asyncio.timeout(_EVIDENCE_CHECK_SECONDS):
            response = await client.validate(
                context_id,
                ResearchValidateRequest(correlation=correlation, evidence=list(locators)),
            )
    except KnowledgeSearchClientError as error:
        return None, error.code == "research_context_stale"
    except TimeoutError:
        return None, False
    return (response.context_id if response.status == "valid" else None), False


def knowledge_tasks(messages: Sequence[BaseMessage]) -> set[str]:
    delegated = {
        message.tool_call_id
        for message in messages if isinstance(message, ToolMessage)
        and message.name in {"check_knowledge_task", "wait_knowledge_task"}
        and isinstance(message.response_metadata.get("knowledgeAsyncTaskId"), str)
    }
    return delegated | {
        call["id"]
        for message in messages if isinstance(message, AIMessage)
        for call in message.tool_calls
        if call.get("id") and call.get("name") == "task"
        and call.get("args", {}).get("subagent_type") == "knowledge-researcher"
    }


def message_dependencies(message: BaseMessage) -> frozenset[str]:
    values = message.response_metadata.get(KNOWLEDGE_DEPENDENCIES, ())
    if not isinstance(values, (list, tuple)):
        return frozenset()
    return frozenset(item for item in values if isinstance(item, str) and item)


def _tool_dependencies(messages: Sequence[BaseMessage]) -> dict[str, frozenset[str]]:
    return {
        call["id"]: message_dependencies(message)
        for message in messages if isinstance(message, AIMessage)
        for call in message.tool_calls if call.get("id")
    }


def _contexts(
    messages: Sequence[BaseMessage], task_ids: set[str]
) -> dict[str, KnowledgeContext | KnowledgeDelivery | None]:
    results = {}
    for message in messages:
        if not isinstance(message, ToolMessage) or message.tool_call_id not in task_ids:
            continue
        packet = None
        if isinstance(message.content, str):
            try:
                packet = KnowledgeContext.model_validate_json(message.content)
            except ValidationError:
                try:
                    packet = KnowledgeDelivery.model_validate_json(message.content)
                except ValidationError:
                    pass
        results[message.tool_call_id] = packet
    return results


async def validate_knowledge_dependencies(
    messages: Sequence[BaseMessage],
    client: KnowledgeSearchClient,
    thread_id: UUID | None,
    *,
    visible: Sequence[BaseMessage] | None = None,
    only: frozenset[str] | None = None,
) -> DependencyValidation:
    task_ids = knowledge_tasks(messages)
    contexts = _contexts(messages, task_ids)
    delegated_ids = {
        message.tool_call_id: message.response_metadata["knowledgeAsyncTaskId"]
        for message in messages if isinstance(message, ToolMessage)
        and message.tool_call_id in task_ids and "knowledgeAsyncTaskId" in message.response_metadata
    }
    tool_dependencies = _tool_dependencies(messages)
    if only is None:
        requested = set()
        for message in messages if visible is None else visible:
            requested.update(message_dependencies(message))
            if isinstance(message, ToolMessage):
                if message.tool_call_id in contexts:
                    requested.add(message.tool_call_id)
                requested.update(tool_dependencies.get(message.tool_call_id, ()))
    else:
        requested = set(only)

    semaphore = asyncio.Semaphore(6)

    def has_evidence(packet: KnowledgeContext | KnowledgeDelivery) -> bool:
        if isinstance(packet, KnowledgeDelivery):
            return bool(packet.citations) and packet.outcome in {"complete", "partial"}
        return packet.status != "unavailable"

    async def verify(task_id: str, packet: KnowledgeContext | KnowledgeDelivery) -> tuple[str, UUID | None, bool]:
        correlation = packet.correlation
        if (
            thread_id is None or packet.context_id is None or correlation is None
            or correlation.thread_id is None
            or correlation.thread_id.root != str(thread_id)
            or correlation.task_tool_call_id is None
            or correlation.task_tool_call_id.root != task_correlation_id(delegated_ids.get(task_id, task_id))
        ):
            return task_id, None, False
        if isinstance(packet, KnowledgeDelivery):
            locators = tuple({
                locator.model_dump_json(): locator
                for citation in packet.citations for locator in citation.locators
            }.values())
        else:
            locators = (*packet.citations, *packet.pending_citations)
        async with semaphore:
            checks = await asyncio.gather(*(
                _check_context(client, packet.context_id, correlation, locators[start : start + 256])
                for start in (range(0, len(locators), 256) if locators else (0,))
            ))
        context_id = checks[0][0] if all(check[0] for check in checks) else None
        revoked = any(check[1] for check in checks)
        return task_id, context_id, revoked

    candidates = {
        key: packet for key in reversed(contexts)
        if key in requested and (packet := contexts[key]) is not None and has_evidence(packet)
    }
    try:
        async with asyncio.timeout(_DEPENDENCY_CHECK_SECONDS):
            checked = await asyncio.gather(*(
                verify(key, candidates[key]) for key in list(candidates)[:_MAX_CONTEXTS]
            ))
    except TimeoutError:
        checked = []
    valid = {key: identifier for key, identifier, _ in checked if identifier is not None}
    revoked = {key for key, _, stale in checked if stale}
    unavailable = frozenset(
        key for key in requested
        if (packet := contexts.get(key)) is not None and not has_evidence(packet)
    )
    reviews = tuple(
        KnowledgeSourceReview.model_validate({
            "taskToolCallId": key,
            "status": "verified" if key in valid else "revoked" if key in revoked else "recheck_required",
        })
        for key in list(candidates)[:_MAX_CONTEXTS] if len(key) <= 256
    )
    return DependencyValidation(valid, unavailable, {key: candidates[key] for key in valid}, reviews)


def _redact(message: BaseMessage, replacement: str) -> BaseMessage:
    fields = {"content": replacement, "additional_kwargs": {}, "response_metadata": {}}
    if isinstance(message, ToolMessage):
        fields["artifact"] = None
    if isinstance(message, AIMessage):
        fields.update(tool_calls=[{**call, "args": {}} for call in message.tool_calls], invalid_tool_calls=[])
    return message.model_copy(update=fields)


def project_valid_knowledge(
    messages: Sequence[BaseMessage],
    validation: DependencyValidation,
    *,
    history: Sequence[BaseMessage] | None = None,
) -> tuple[BaseMessage, ...]:
    history = messages if history is None else history
    tasks = knowledge_tasks(history)
    tool_dependencies = _tool_dependencies(history)
    projected = []
    for message in messages:
        dependencies = message_dependencies(message)
        if isinstance(message, ToolMessage):
            task = message.tool_call_id
            dependencies |= tool_dependencies.get(task, frozenset())
            if task in tasks and task not in validation.unavailable:
                dependencies |= {task}
        projected.append(
            _redact(message, STALE_KNOWLEDGE) if dependencies.difference(validation.context_ids) else message
        )
    return tuple(projected)


def available_dependencies(
    messages: Sequence[BaseMessage], validation: DependencyValidation,
    *, history: Sequence[BaseMessage],
) -> frozenset[str]:
    tool_dependencies = _tool_dependencies(history)
    active = set()
    for message in messages:
        if message.content == STALE_KNOWLEDGE:
            continue
        dependencies = message_dependencies(message)
        if isinstance(message, ToolMessage):
            dependencies |= tool_dependencies.get(message.tool_call_id, frozenset())
            if message.tool_call_id in validation.context_ids:
                dependencies |= {message.tool_call_id}
        if dependencies.issubset(validation.context_ids):
            active.update(dependencies)
    return frozenset(active)


def prepare_knowledge_compaction(messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    """Keep scoped knowledge out of persistent model summaries and history files."""
    tasks = knowledge_tasks(messages)
    derived_calls = _tool_dependencies(messages)
    return [
        _redact(message, _COMPACTED_KNOWLEDGE)
        if message_dependencies(message) or (
            isinstance(message, ToolMessage)
            and (message.tool_call_id in tasks or derived_calls.get(message.tool_call_id))
        ) else message
        for message in messages
    ]


class KnowledgeSafeSummarization(AgentMiddleware):
    """Use Deep Agents compaction with a safe view of scoped evidence."""

    @property
    def name(self) -> str:
        return "SummarizationMiddleware"

    def __init__(self, summarization: AgentMiddleware, *, runtime_backend=None):
        self._summarization = summarization
        self._runtime_backend = runtime_backend
        self.state_schema = self._summarization.state_schema

    def _for_request(self, request):
        if self._runtime_backend is None:
            return self._summarization
        from deepagents.middleware.summarization import SummarizationMiddleware
        from langchain_core.language_models import BaseChatModel
        from langchain_core.runnables import RunnableBinding
        from langgraph.config import get_config

        from src.agent.middleware.context_tokens import (
            compaction_trigger, estimate_input_tokens, request_input_limit,
        )

        model_id = get_config().get("metadata", {}).get("context.model", "")
        model = request.model
        while isinstance(model, RunnableBinding):
            model = model.bound
        limit = request_input_limit(request, model_id)
        if not isinstance(model, BaseChatModel) or limit is None:
            return self._summarization
        summary_model = model.model_copy(update={
            "profile": {**(model.profile or {}), "max_input_tokens": limit},
        })

        def count(messages, *, tools=None):
            return estimate_input_tokens(request.override(
                system_message=None, messages=list(messages), tools=list(tools or ()),
            ))

        return SummarizationMiddleware(
            model=summary_model, backend=self._runtime_backend,
            trigger=("tokens", compaction_trigger(limit)), keep=("fraction", 0.1),
            token_counter=count, trim_tokens_to_summarize=max(1, limit * 9 // 10),
        )

    async def awrap_model_call(self, request, handler):
        if self._runtime_backend is not None:
            from asyncio import to_thread
            from src.agent.middleware.context_tokens import estimate_input_tokens

            # Provider tokenizers can perform cache I/O on their first use.
            await to_thread(estimate_input_tokens, request)
        safe = prepare_knowledge_compaction(request.messages)
        if self._runtime_backend is not None:
            from langchain_core.messages import AIMessage

            safe = [
                message.model_copy(update={"usage_metadata": None})
                if isinstance(message, AIMessage) and message.usage_metadata is not None
                else message
                for message in safe
            ]
        restore = {
            id(masked): original for masked, original in zip(safe, request.messages, strict=True)
            if masked is not original
        }

        async def restore_retained(compacted):
            messages = [restore.get(id(message), message) for message in compacted.messages]
            return await handler(compacted.override(messages=messages))

        return await self._for_request(request).awrap_model_call(request.override(messages=safe), restore_retained)
