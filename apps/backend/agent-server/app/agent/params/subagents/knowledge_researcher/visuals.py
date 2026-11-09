"""Project authorized image bytes into model requests without changing graph state."""

from __future__ import annotations

import asyncio
import base64
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from langchain.agents.middleware import AgentMiddleware, wrap_model_call
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.runnables.config import ensure_config, set_config_context
from langsmith.run_helpers import tracing_context
from openai import APIError
from pydantic import ValidationError

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClient,
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.config import LIMITS
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    EvidenceLocator,
    ResearchValidateRequest,
    SafeSearchCorrelation,
    VisualEvidenceReference,
    VisualReadRequest,
)
from app.agent.params.subagents.knowledge_researcher.schemas import KnowledgeContext
from app.agent.params.subagents.knowledge_researcher.scope import task_correlation_id
from app.agent.params.subagents.knowledge_researcher.state import ResearchToolContext
from app.agent.run_context import EffectiveRunContext
from app.attachments.model_capabilities import model_capabilities

_STALE = "该次知识研究的证据已失效或当前无法复核，请重新研究。"
_UNSUPPORTED = "当前模型未接收图像。可使用已经核验的文字和来源。"
_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class VisualBudget:
    remaining_count: int = LIMITS.max_visual_count
    remaining_bytes: int = LIMITS.max_visual_bytes_total


async def _validated_context_id(
    client: KnowledgeSearchClient,
    context_id: UUID,
    correlation: SafeSearchCorrelation,
    locators: Sequence[EvidenceLocator],
) -> UUID | None:
    if not locators:
        return None
    try:
        async with asyncio.timeout(8):
            response = await client.validate(
                context_id,
                ResearchValidateRequest(correlation=correlation, evidence=list(locators)),
            )
    except (KnowledgeSearchClientError, TimeoutError):
        return None
    return response.context_id if response.status == "valid" else None


async def _visual_blocks(
    client: KnowledgeSearchClient,
    context_id: UUID,
    correlation: SafeSearchCorrelation,
    references: Sequence[VisualEvidenceReference],
    budget: VisualBudget,
) -> tuple[list[dict[str, str]], list[str]]:
    blocks: list[dict[str, str]] = []
    encoded: list[str] = []
    for ref in references:
        if budget.remaining_count <= 0 or budget.remaining_bytes < ref.size_bytes:
            break
        if ref.size_bytes > LIMITS.max_visual_bytes_each:
            continue
        try:
            async with asyncio.timeout(8):
                data = await client.visual(
                    context_id, VisualReadRequest(correlation=correlation, visual=ref)
                )
        except (KnowledgeSearchClientError, TimeoutError):
            continue
        budget.remaining_count -= 1
        budget.remaining_bytes -= len(data)
        value = base64.b64encode(data).decode("ascii")
        label = ref.location.model_dump_json(by_alias=True, exclude_none=True)
        blocks.append({"type": "text", "text": f"以下原图对应资料位置 {label}。"})
        blocks.append({"type": "image", "base64": value, "mime_type": ref.mime_type})
        encoded.append(value)
    return blocks, encoded


def _copy_with_images(
    message: ToolMessage, blocks: list[dict[str, str]], *, incomplete: bool
) -> ToolMessage:
    content = [{"type": "text", "text": message.content}] if isinstance(message.content, str) else list(message.content)
    content.extend(blocks)
    if incomplete:
        content.append({"type": "text", "text": "部分图像证据当前无法交付，请明确说明缺口。"})
    return message.model_copy(update={"content": content, "artifact": None})


async def _invoke_private(request, handler, messages, encoded):
    projected = request.override(messages=messages)
    if not encoded:
        return await handler(projected)
    with tracing_context(enabled=False):
        private_config = {**ensure_config(), "callbacks": []}
        with set_config_context(private_config) as private_context:
            try:
                response = await asyncio.create_task(handler(projected), context=private_context)
            except (APIError, ValueError):
                return AIMessage(content="当前模型未能接收已核验的图像证据。")
    rendered = repr(response)
    if any(value in rendered for value in encoded):
        return AIMessage(content="图像证据可以查看，模型输出未通过证据交付校验。")
    _LOGGER.info("knowledge visual request image_count=%d", len(encoded))
    return response


def create_child_visual_middleware(client: KnowledgeSearchClient):
    @wrap_model_call
    async def deliver_child_visuals(request, handler):
        context = request.runtime.context
        if not isinstance(context, ResearchToolContext) or not model_capabilities(request.model).tool_images:
            return await handler(request)
        messages = list(request.messages)
        encoded = []
        budget = VisualBudget()
        for index in range(len(messages) - 1, -1, -1):
            message = messages[index]
            if (
                not isinstance(message, ToolMessage)
                or message.name not in {"search_knowledge", "read_knowledge"}
                or not isinstance(message.artifact, dict)
                or not message.artifact.get("visuals")
            ):
                continue
            try:
                locators = [
                    EvidenceLocator.model_validate(value) for value in message.artifact.get("locators", ())
                ][:32]
                refs = [
                    VisualEvidenceReference.model_validate(value)
                    for value in message.artifact["visuals"]
                ][:12]
            except (TypeError, ValidationError):
                continue
            revisions = {locator.canonical_revision_id for locator in locators}
            refs = [ref for ref in refs if ref.canonical_revision_id in revisions]
            if not refs:
                continue
            valid_id = await _validated_context_id(client, context.context_id, context.correlation, locators)
            if valid_id is None:
                messages[index] = message.model_copy(update={"content": _STALE, "artifact": None})
                continue
            blocks, images = await _visual_blocks(client, valid_id, context.correlation, refs, budget)
            messages[index] = _copy_with_images(message, blocks, incomplete=len(images) != len(refs))
            encoded.extend(images)
            if budget.remaining_count <= 0:
                break
        return await _invoke_private(request, handler, messages, encoded)

    return deliver_child_visuals


def _knowledge_tasks(messages: Sequence[BaseMessage]) -> set[str]:
    return {
        call["id"]
        for message in messages if isinstance(message, AIMessage)
        for call in message.tool_calls
        if call.get("id") and call.get("name") == "task"
        and call.get("args", {}).get("subagent_type") == "knowledge-researcher"
    }


class KnowledgeVisualDeliveryMiddleware(AgentMiddleware):
    """Resolve and project completed task evidence on the parent's model request."""

    def __init__(self, effective: EffectiveRunContext | None, client: KnowledgeSearchClient | None = None):
        self._effective = effective
        self._client = client if client is not None else KnowledgeSearchClient()

    async def awrap_model_call(self, request, handler):
        task_ids = _knowledge_tasks(request.messages)
        if not task_ids:
            return await handler(request)
        messages = list(request.messages)
        encoded = []
        budget = VisualBudget()
        allow_images = model_capabilities(request.model).tool_images
        for index in range(len(messages) - 1, -1, -1):
            message = messages[index]
            if (
                not isinstance(message, ToolMessage)
                or message.tool_call_id not in task_ids
            ):
                continue
            if not isinstance(message.content, str):
                messages[index] = message.model_copy(update={"content": _STALE, "artifact": None})
                continue
            try:
                context = KnowledgeContext.model_validate_json(message.content)
            except ValidationError:
                messages[index] = message.model_copy(update={"content": _STALE, "artifact": None})
                continue
            if context.status == "unavailable":
                continue
            correlation = context.correlation
            if (
                context.context_id is None or correlation is None or self._effective is None
                or correlation.model_dump(mode="json").get("thread_id") != str(self._effective.thread_id)
                or correlation.model_dump(mode="json").get("task_tool_call_id") != task_correlation_id(message.tool_call_id)
            ):
                messages[index] = message.model_copy(update={"content": _STALE, "artifact": None})
                continue
            valid_id = await _validated_context_id(
                self._client, context.context_id, correlation, (*context.citations, *context.pending_citations)
            )
            if valid_id is None:
                messages[index] = message.model_copy(update={"content": _STALE, "artifact": None})
                continue
            if not context.visuals:
                continue
            if not allow_images:
                messages[index] = message.model_copy(update={"content": message.content + "\n" + _UNSUPPORTED})
                continue
            blocks, images = await _visual_blocks(self._client, valid_id, correlation, context.visuals, budget)
            messages[index] = _copy_with_images(message, blocks, incomplete=len(images) != len(context.visuals))
            encoded.extend(images)
        return await _invoke_private(request, handler, messages, encoded)
