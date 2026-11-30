"""Project authorized image bytes into model requests without changing graph state."""

from __future__ import annotations

import asyncio
import base64
import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from io import BytesIO
from uuid import UUID

from langchain.agents.middleware import AgentMiddleware, ModelResponse, wrap_model_call
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.runnables.config import ensure_config, set_config_context
from langsmith.run_helpers import tracing_context
from openai import APIError
from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError

from src.agent.subagents.knowledge_researcher.client import (
    KnowledgeSearchClient,
    KnowledgeSearchClientError,
)
from src.agent.subagents.knowledge_researcher.config import LIMITS
from src.agent.subagents.knowledge_researcher.contracts_generated import (
    EvidenceLocator,
    SafeSearchCorrelation,
    VisualEvidenceReference,
    VisualReadRequest,
)
from src.agent.subagents.knowledge_researcher.dependencies import (
    REVOKED_KNOWLEDGE,
    STALE_KNOWLEDGE,
    UNCONFIRMED_KNOWLEDGE,
    DependencyValidation,
    available_dependencies,
    message_dependencies,
    project_valid_knowledge,
    validate_knowledge_dependencies,
    validated_context_id,
)
from src.agent.subagents.knowledge_researcher.schemas import (
    KNOWLEDGE_DEPENDENCIES,
    KNOWLEDGE_SOURCE_REVIEW,
    KnowledgeContext,
    KnowledgeDelivery,
    KnowledgeSourceReview,
)
from src.agent.subagents.knowledge_researcher.state import ResearchRun
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.attachments.model_capabilities import model_capabilities

_UNSUPPORTED = "当前模型未接收图像。可使用已经核验的文字和来源。"
_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class VisualBudget:
    remaining_count: int = LIMITS.max_visual_count
    remaining_bytes: int = LIMITS.max_visual_bytes_total
    shown: set[str] = field(default_factory=set)


def _visual_sections(data: bytes) -> tuple[bytes, ...]:
    """Keep both halves of a large source region readable at model input scale."""
    try:
        with Image.open(BytesIO(data)) as image:
            width, height = image.size
            if min(width, height) < 350 or width * height > 4_000_000:
                return ()
            sections = []
            for box in ((0, 0, width, height * 3 // 5), (0, height * 2 // 5, width, height)):
                with image.crop(box) as section, BytesIO() as output:
                    section.save(output, "PNG")
                    sections.append(output.getvalue())
            return tuple(sections)
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError):
        return ()


async def _visual_blocks(
    client: KnowledgeSearchClient,
    context_id: UUID,
    correlation: SafeSearchCorrelation,
    references: Sequence[VisualEvidenceReference],
    budget: VisualBudget,
    *,
    inspect_regions: bool = False,
) -> tuple[list[dict], list[str]]:
    blocks = []
    encoded: list[str] = []
    for ref in references:
        key = ref.model_dump_json()
        if key in budget.shown:
            continue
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
        label = ref.location.model_dump_json(by_alias=True, exclude_none=True)
        location = ref.location
        sections = ()
        if (inspect_regions and budget.remaining_count >= 3 and len(references) == 2
                and location.kind == "page" and location.region is not None
                and any(other.location.kind == "page" and other.location.region is None
                        and other.location.physical_page == location.physical_page for other in references)):
            sections = await asyncio.to_thread(_visual_sections, data)
            if max(map(len, sections), default=0) > LIMITS.max_visual_bytes_each or (
                    sum(map(len, sections)) + max(other.size_bytes for other in references)
                    > budget.remaining_bytes):
                sections = ()
        views = tuple(zip(("上部局部", "下部局部"), sections)) if sections else (("原图", data),)
        for name, view in views:
            budget.remaining_count -= 1
            budget.remaining_bytes -= len(view)
            value = base64.b64encode(view).decode("ascii")
            mime_type = "image/png" if sections else ref.mime_type
            blocks.append({"type": "text", "text": f"以下{name}对应同版原图位置 {label}。"})
            blocks.append({"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{value}", "detail": "high"}})
            encoded.append(value)
        budget.shown.add(key)
    return blocks, encoded


def _copy_with_images(
    message: ToolMessage, blocks: list[dict], *, incomplete: bool
) -> ToolMessage:
    content = [{"type": "text", "text": message.content}] if isinstance(message.content, str) else list(message.content)
    content.extend(blocks)
    if incomplete:
        content.append({"type": "text", "text": "部分图像证据当前无法交付，请明确说明缺口。"})
    return message.model_copy(update={"content": content, "artifact": None})


async def _invoke_private(request, handler, messages, encoded, *, hold_until_verified=False):
    projected = request.override(messages=messages)
    if not encoded and not hold_until_verified:
        return await handler(projected)
    with tracing_context(enabled=False):
        private_config = {**ensure_config(), "callbacks": []}
        with set_config_context(private_config) as private_context:
            try:
                response = await asyncio.create_task(handler(projected), context=private_context)
            except (APIError, ValueError):
                if not encoded:
                    raise
                return AIMessage(content="当前模型未能接收已核验的图像证据。")
    rendered = repr(response)
    if any(value in rendered for value in encoded):
        return AIMessage(content="图像证据可以查看，模型输出未通过证据交付校验。")
    if encoded:
        _LOGGER.info("knowledge visual request image_count=%d", len(encoded))
    return response


def create_child_visual_middleware(client: KnowledgeSearchClient):
    @wrap_model_call
    async def deliver_child_visuals(request, handler):
        context = request.runtime.context
        if not isinstance(context, ResearchRun):
            return await handler(request)
        current_id = (await context.snapshot()).id
        messages = list(request.messages)
        encoded = []
        budget = VisualBudget()
        allow_images = model_capabilities(request.model).tool_images
        scoped_results = []
        evidence = {}
        for index in range(len(messages) - 1, -1, -1):
            message = messages[index]
            if (
                not isinstance(message, ToolMessage)
                or message.name != "read_visual"
                or not isinstance(message.artifact, dict)
                or not message.artifact.get("locators")
            ):
                continue
            try:
                locators = [
                    EvidenceLocator.model_validate(value) for value in message.artifact.get("locators", ())
                ][:32]
                refs = [
                    VisualEvidenceReference.model_validate(value)
                    for value in message.artifact.get("visuals", ())
                ][:12]
            except (TypeError, ValidationError):
                messages[index] = message.model_copy(update={"content": STALE_KNOWLEDGE, "artifact": None})
                continue
            evidence.update((locator.model_dump_json(), locator) for locator in locators)
            scoped_results.append((index, message, locators, refs))
        if not scoped_results:
            return await handler(request.override(messages=messages))
        locators = tuple(evidence.values())
        valid_id = await validated_context_id(client, current_id, context.correlation, locators)
        # Keep the first observed image of each source available across rounds.
        # Later reads of other sources must not evict a previously examined figure.
        for index, message, message_locators, refs in reversed(scoped_results):
            if valid_id is None:
                messages[index] = message.model_copy(update={"content": STALE_KNOWLEDGE, "artifact": None})
                continue
            if not refs:
                continue
            if not allow_images:
                messages[index] = _copy_with_images(message, [], incomplete=True)
                continue
            revisions = {locator.canonical_revision_id for locator in message_locators}
            refs = [ref for ref in refs if ref.canonical_revision_id in revisions]
            blocks, images = await _visual_blocks(client, valid_id, context.correlation, refs, budget, inspect_regions=True)
            messages[index] = _copy_with_images(message, blocks, incomplete=any(
                ref.model_dump_json() not in budget.shown | context.shown_visuals for ref in refs
            ))
            encoded.extend(images)
        response = await _invoke_private(
            request, handler, messages, encoded, hold_until_verified=valid_id is not None,
        )
        if valid_id is not None and await validated_context_id(client, valid_id, context.correlation, locators) is None:
            return AIMessage(content=STALE_KNOWLEDGE)
        if valid_id is not None and isinstance(response, ModelResponse):
            context.shown_visuals.update(budget.shown)
        return response

    return deliver_child_visuals


def _with_provenance(response, dependencies: frozenset[str], reviews: Sequence[KnowledgeSourceReview]):
    if not dependencies and not reviews:
        return response

    def tag(message):
        metadata = dict(message.response_metadata)
        if dependencies:
            metadata[KNOWLEDGE_DEPENDENCIES] = sorted(dependencies)
        if reviews:
            metadata[KNOWLEDGE_SOURCE_REVIEW] = [item.model_dump(by_alias=True) for item in reviews]
        return message.model_copy(update={"response_metadata": metadata})

    if isinstance(response, AIMessage):
        return tag(response)
    return ModelResponse(
        result=[tag(message) for message in response.result],
        structured_response=response.structured_response,
    )


class KnowledgeVisualDeliveryMiddleware(AgentMiddleware):
    """Resolve and project completed task evidence on the parent's model request."""

    def __init__(self, effective: EffectiveRunContext | None, client: KnowledgeSearchClient | None = None):
        self._effective = effective
        self._client = client if client is not None else KnowledgeSearchClient()
        self._pending_checks: dict[tuple[str | int, frozenset[str]], asyncio.Future[DependencyValidation]] = {}

    async def awrap_model_call(self, request, handler):
        thread_id = self._effective.thread_id if self._effective else None
        history = getattr(request, "state", {}).get("messages", request.messages)
        validation = await validate_knowledge_dependencies(
            history, self._client, thread_id, visible=request.messages,
        )
        messages = list(project_valid_knowledge(request.messages, validation, history=history))
        dependencies = available_dependencies(messages, validation, history=history)
        seen_sources: set[str] = set()
        for index, message in enumerate(messages):
            if not isinstance(message, ToolMessage) or message is not request.messages[index]:
                continue
            delivery = validation.packets.get(message.tool_call_id)
            if isinstance(delivery, KnowledgeDelivery):
                messages[index] = message.model_copy(update={"content": delivery.model_input_json(seen_sources=seen_sources)})
        encoded = []
        budget = VisualBudget()
        allow_images = model_capabilities(request.model).tool_images
        for index in range(len(messages) - 1, -1, -1):
            message = messages[index]
            if not isinstance(message, ToolMessage) or message is not request.messages[index]:
                continue
            context = validation.packets.get(message.tool_call_id)
            if not isinstance(context, KnowledgeContext) or not context.visuals or not context.correlation:
                continue
            if not allow_images:
                messages[index] = message.model_copy(update={"content": message.content + "\n" + _UNSUPPORTED})
                continue
            blocks, images = await _visual_blocks(
                self._client, validation.context_ids[message.tool_call_id], context.correlation, context.visuals, budget,
            )
            messages[index] = _copy_with_images(message, blocks, incomplete=any(ref.model_dump_json() not in budget.shown for ref in context.visuals))
            encoded.extend(images)
        response = await _invoke_private(
            request, handler, messages, encoded, hold_until_verified=bool(dependencies),
        )
        if not dependencies:
            return _with_provenance(response, dependencies, validation.reviews)
        confirmed = await validate_knowledge_dependencies(history, self._client, thread_id, only=dependencies)
        reviews = {item.task_tool_call_id: item for item in (*validation.reviews, *confirmed.reviews)}
        if dependencies.difference(confirmed.context_ids):
            return _with_provenance(AIMessage(content=STALE_KNOWLEDGE), frozenset(), tuple(reviews.values()))
        return _with_provenance(response, dependencies, tuple(reviews.values()))

    async def _validate_tool_batch(self, message: AIMessage, history, dependencies):
        key = (message.id if message.id is not None else id(message), dependencies)
        pending = self._pending_checks.get(key)
        if pending is not None:
            return await asyncio.shield(pending)

        pending = asyncio.get_running_loop().create_future()
        self._pending_checks[key] = pending
        try:
            thread_id = self._effective.thread_id if self._effective else None
            result = await validate_knowledge_dependencies(history, self._client, thread_id, only=dependencies)
        except asyncio.CancelledError:
            pending.cancel()
            raise
        except Exception as error:
            pending.set_exception(error)
            pending.exception()
            raise
        else:
            pending.set_result(result)
            return result
        finally:
            self._pending_checks.pop(key)

    async def awrap_tool_call(self, request, handler):
        history = request.state.get("messages", ())
        call_id = request.tool_call.get("id")
        message = next((
            message for message in reversed(history) if isinstance(message, AIMessage)
            and any(call.get("id") == call_id for call in message.tool_calls)
        ), None)
        dependencies = message_dependencies(message) if message is not None else frozenset()
        if message is not None and dependencies:
            valid = await self._validate_tool_batch(message, history, dependencies)
            if dependencies.difference(valid.context_ids):
                revoked = any(review.status == "revoked" for review in valid.reviews)
                _LOGGER.info("knowledge_tool_evidence_check status=%s", "revoked" if revoked else "recheck_required")
                return ToolMessage(
                    content=REVOKED_KNOWLEDGE if revoked else UNCONFIRMED_KNOWLEDGE,
                    name=request.tool_call["name"], tool_call_id=call_id, status="error",
                )
        return await handler(request)
