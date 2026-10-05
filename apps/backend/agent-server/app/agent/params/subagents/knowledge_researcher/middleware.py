from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Iterable, Mapping, Sequence
from typing import Annotated, NotRequired

from langchain.agents.middleware import (
    AgentMiddleware,
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
)
from langchain.agents.middleware.types import (
    AgentState,
    ModelResponse,
    PrivateStateAttr,
)
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables.config import ensure_config, set_config_context
from langgraph.channels.untracked_value import UntrackedValue
from langsmith.run_helpers import tracing_context

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.observability import (
    emit_visual_event,
)
from app.agent.params.subagents.knowledge_researcher.page_claims import (
    citation_page_claims_match,
)
from app.agent.params.subagents.knowledge_researcher.registry import (
    EvidenceRegistryError,
    KnowledgeToolArtifact,
    build_registry,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeResearchDraft,
    KnowledgeResearchResult,
    ResearchAttempts,
)
from app.agent.params.subagents.knowledge_researcher.tools import EphemeralVisualCache

_CITATION_RE = re.compile(r"\[E[1-9][0-9]*\]")
_VISUAL_CLAIM_RE = re.compile(
    r"\b(?:image|picture|photograph|chart|diagram)\b|(?:图像|图片|图表|照片)",
    re.IGNORECASE,
)
_SAFE_FAILURE = "无法验证知识库证据，暂不提供结论。"
_LOGGER = logging.getLogger(__name__)


def _safe_model_error_category(error: Exception) -> str:
    name = type(error).__name__
    if name in {"BadRequestError", "UnprocessableEntityError"}:
        return "provider_request_rejected"
    if name in {"APITimeoutError", "APIConnectionError"}:
        return "provider_unavailable"
    if name in {"ValidationError", "ValueError", "TypeError"}:
        return "model_contract_error"
    return "model_invocation_error"


def _sanitize_child_model_response(response, visual_parts=()):
    """Drop reasoning/encrypted blocks before LangGraph streams or checkpoints."""
    if isinstance(response, AIMessage):
        messages = [response]
        structured = None
        direct = True
    elif isinstance(response, ModelResponse):
        messages = response.result
        structured = response.structured_response
        direct = False
    else:
        return AIMessage(content=_SAFE_FAILURE)
    cleaned = []
    for message in messages:
        if isinstance(message, ToolMessage):
            if len(str(message.content)) > 12_000 or message.artifact is not None:
                return AIMessage(content=_SAFE_FAILURE)
            cleaned.append(message)
            continue
        if not isinstance(message, AIMessage):
            return AIMessage(content=_SAFE_FAILURE)
        if isinstance(message.content, str):
            text = message.content
        elif isinstance(message.content, list):
            text = "\n".join(
                block["text"]
                for block in message.content
                if isinstance(block, dict)
                and block.get("type") == "text"
                and isinstance(block.get("text"), str)
            )
        else:
            text = ""
        if len(text) > 12_000 or len(str(message.tool_calls)) > 32_000:
            return AIMessage(content=_SAFE_FAILURE)
        cleaned.append(
            message.model_copy(
                update={
                    "content": text,
                    "additional_kwargs": {},
                }
            )
        )
    if any(
        part.data_base64 in str(cleaned) or part.data_base64 in str(structured)
        for part in visual_parts
    ):
        return AIMessage(content=_SAFE_FAILURE)
    return (
        cleaned[0]
        if direct
        else ModelResponse(result=cleaned, structured_response=structured)
    )


class KnowledgeDeadlineState(AgentState):
    knowledge_deadline: NotRequired[Annotated[float, UntrackedValue, PrivateStateAttr]]


class KnowledgeDeadlineMiddleware(AgentMiddleware):
    """One invocation-local clock, following pinned LangChain's run-limit state pattern."""

    state_schema = KnowledgeDeadlineState

    def __init__(self, visual_cache: EphemeralVisualCache | None = None) -> None:
        self.visual_cache = visual_cache

    def before_agent(
        self, state: Mapping[str, object], runtime: object
    ) -> dict[str, float]:
        del state, runtime
        return {"knowledge_deadline": time.monotonic() + 180.0}

    async def awrap_model_call(self, request, handler):
        state = request.state if isinstance(request.state, Mapping) else {}
        deadline = state.get("knowledge_deadline")
        if not isinstance(deadline, float) or deadline <= time.monotonic():
            if self.visual_cache is not None:
                self.visual_cache.clear()
            return AIMessage(content=_SAFE_FAILURE)
        tool_call_id = next(
            (
                message.tool_call_id
                for message in reversed(request.messages)
                if isinstance(message, ToolMessage)
                and message.name == "search_knowledge"
                and self.visual_cache is not None
                and self.visual_cache.peek(message.tool_call_id)
            ),
            None,
        )
        parts = (
            self.visual_cache.peek(tool_call_id)
            if self.visual_cache and tool_call_id
            else ()
        )
        if parts:
            try:
                registry = build_registry(request.messages)
                labels = tuple(registry.id_for_key(part.evidence_key) for part in parts)
                if any(label is None for label in labels):
                    raise ValueError("unmapped visual evidence")
            except ValueError:
                self.visual_cache.clear()
                return AIMessage(content=_SAFE_FAILURE)
            image_blocks = [
                {
                    "type": "image",
                    "base64": part.data_base64,
                    "mime_type": part.mime_type,
                }
                for part in parts
            ]
            copied_messages = list(request.messages)
            human_index = next(
                (
                    index
                    for index, message in enumerate(copied_messages)
                    if isinstance(message, HumanMessage)
                ),
                None,
            )
            if human_index is None:
                self.visual_cache.clear()
                return AIMessage(content=_SAFE_FAILURE)
            original_human = copied_messages[human_index]
            original_blocks = (
                [{"type": "text", "text": original_human.content}]
                if isinstance(original_human.content, str)
                else list(original_human.content)
            )
            copied_messages[human_index] = original_human.model_copy(
                update={
                    "content": [
                        *original_blocks,
                        {
                            "type": "text",
                            "text": (
                                "以下是检索结果的临时图像证据，依次对应 "
                                + ", ".join(f"[{label}]" for label in labels)
                                + "。只能根据实际可见内容作结论。"
                            ),
                        },
                        *image_blocks,
                    ]
                }
            )
            ephemeral = request.override(messages=copied_messages)
        else:
            ephemeral = request
        visual_started = time.monotonic() if parts else None
        visual_ok = False
        try:
            async with asyncio.timeout_at(deadline):
                if parts:
                    with tracing_context(enabled=False):
                        # The pinned task wrapper also forwards explicit parent
                        # callbacks. An isolated child context is required:
                        # tracing_context alone does not remove those handlers.
                        private_config = {**ensure_config(), "callbacks": []}
                        with set_config_context(private_config) as private_context:
                            response = await asyncio.create_task(
                                handler(ephemeral), context=private_context
                            )
                else:
                    response = await handler(ephemeral)
                response = _sanitize_child_model_response(response, parts)
                visual_ok = True
                if parts and tool_call_id and self.visual_cache is not None:
                    self.visual_cache.take(tool_call_id)
                return response
        except TimeoutError:
            return AIMessage(content=_SAFE_FAILURE)
        except Exception as error:
            # Provider/model exception objects can contain serialized prompts.
            # No prompt or image bytes cross the task error boundary.
            _LOGGER.warning(
                "knowledge model call failed category=%s",
                _safe_model_error_category(error),
            )
            return AIMessage(content=_SAFE_FAILURE)
        finally:
            if parts and visual_started is not None:
                emit_visual_event(
                    parts,
                    ok=visual_ok,
                    elapsed_ms=int((time.monotonic() - visual_started) * 1000),
                )
            if (
                parts
                and self.visual_cache is not None
                and tool_call_id
                and self.visual_cache.peek(tool_call_id)
            ):
                self.visual_cache.clear()

    async def awrap_tool_call(self, request, handler):
        state = request.state if isinstance(request.state, Mapping) else {}
        deadline = state.get("knowledge_deadline")
        if not isinstance(deadline, float) or deadline <= time.monotonic():
            if self.visual_cache is not None:
                self.visual_cache.clear()
            return ToolMessage(
                content=_SAFE_FAILURE,
                tool_call_id=request.tool_call["id"],
                name="search_knowledge",
                status="error",
            )
        try:
            async with asyncio.timeout_at(deadline):
                return await handler(request)
        except (TimeoutError, KnowledgeSearchClientError, ValueError) as error:
            category = (
                error.code
                if isinstance(error, KnowledgeSearchClientError)
                and error.code
                in {
                    "knowledge_scope_invalid",
                    "knowledge_scope_empty",
                    "snapshot_unstable",
                    "embedding_unavailable",
                    "qdrant_unavailable",
                    "qdrant_schema_mismatch",
                    "artifact_unavailable",
                    "invalid_visual_asset",
                    "request_timeout",
                    "internal_failure",
                }
                else "request_timeout"
                if isinstance(error, TimeoutError)
                else "tool_contract_error"
            )
            _LOGGER.warning("knowledge search call failed category=%s", category)
            if self.visual_cache is not None:
                self.visual_cache.clear()
            return ToolMessage(
                content=_SAFE_FAILURE,
                tool_call_id=request.tool_call["id"],
                name="search_knowledge",
                status="error",
            )


def _invalid_result(
    result: KnowledgeResearchResult, *, category: str = "evidence_contract"
) -> KnowledgeResearchResult:
    # Only fixed categories cross the log boundary; never log answer/evidence.
    _LOGGER.warning("knowledge research validation failed category=%s", category)
    return result.model_copy(
        update={
            "status": "failed",
            "answer": _SAFE_FAILURE,
            "cited_evidence_ids": (),
            "evidence": (),
            "limitations": ("知识库证据未通过验证。",),
            "termination_reason": "invalid_evidence_result",
        }
    )


def validate_research_result(
    result: KnowledgeResearchResult,
    messages: Iterable[object],
    *,
    inspected_visual_keys: Iterable[str] = (),
) -> KnowledgeResearchResult:
    try:
        registry = build_registry(messages)
    except EvidenceRegistryError as error:
        return _invalid_result(result, category=f"registry_{error.category}")
    except ValueError:
        return _invalid_result(result, category="registry")
    cited = tuple(f"[{item}]" for item in result.cited_evidence_ids)
    found = tuple(dict.fromkeys(_CITATION_RE.findall(result.answer)))
    inspected = set(inspected_visual_keys)
    pages_match = citation_page_claims_match(result.answer, registry.evidence)
    if (
        result.snapshot_id != registry.snapshot_id
        or len(set(cited)) != len(cited)
        or cited != found
        or any(item not in registry.evidence for item in result.cited_evidence_ids)
        or not pages_match
        or result.evidence
        != tuple(
            registry.evidence[item]
            for item in result.cited_evidence_ids
            if item in registry.evidence
        )
        or (result.status in {"success", "partial"} and not cited)
        or (result.status == "no_evidence" and (cited or result.evidence))
        or (result.status == "no_evidence" and registry.evidence)
        or (result.status in {"failed", "stopped"} and (cited or result.evidence))
        # An image metadata flag does not show the child model actually saw it.
        or (
            _VISUAL_CLAIM_RE.search(result.answer) is not None
            and not any(
                item.has_visual and item.evidence_key in inspected
                for item in result.evidence
            )
        )
    ):
        return _invalid_result(
            result, category="page_claim" if not pages_match else "evidence_contract"
        )
    if result.status in {"failed", "stopped"}:
        return result.model_copy(
            update={
                "answer": "知识库研究未完成，暂不提供结论。",
                "limitations": ("研究未完成。",),
                "termination_reason": (
                    "stopped"
                    if result.status == "stopped"
                    else "invalid_evidence_result"
                    if result.termination_reason == "invalid_evidence_result"
                    else "reported_failure"
                ),
            }
        )
    if result.status == "no_evidence":
        return result.model_copy(
            update={
                "answer": "知识库中未找到可引用的证据，无法给出可靠结论。",
                "limitations": ("没有可引用证据。",),
                "termination_reason": "no_evidence",
            }
        )
    return result


class KnowledgeEvidenceValidationMiddleware(AgentMiddleware):
    def __init__(self, visual_cache: EphemeralVisualCache | None = None) -> None:
        self.visual_cache = visual_cache

    def after_agent(
        self, state: Mapping[str, object], runtime: object
    ) -> dict[str, KnowledgeResearchResult]:
        del runtime
        messages = state.get("messages", ())
        try:
            registry = build_registry(
                messages if isinstance(messages, Sequence) else ()
            )
        except ValueError:
            registry = None
        raw = state.get("structured_response")
        try:
            result = KnowledgeResearchResult.model_validate(
                raw.model_dump() if isinstance(raw, KnowledgeResearchDraft) else raw
            )
        except Exception:
            result = KnowledgeResearchResult(
                status="failed",
                answer=_SAFE_FAILURE,
                cited_evidence_ids=(),
                evidence=(),
                limitations=("知识库结果未通过验证。",),
                termination_reason="invalid_evidence_result",
                snapshot_id=registry.snapshot_id if registry else None,
                attempts=ResearchAttempts(
                    logical_searches=0, physical_searches=0, model_calls=0
                ),
                elapsed_ms=0,
            )
        actual_tool_messages = (
            tuple(
                message
                for message in messages
                if isinstance(message, ToolMessage)
                and message.name == "search_knowledge"
            )
            if isinstance(messages, Sequence)
            else ()
        )
        physical = 0
        try:
            for message in actual_tool_messages:
                physical += KnowledgeToolArtifact.model_validate(
                    message.artifact
                ).physical_attempts
        except Exception:
            physical = 7
        model_count = state.get("run_model_call_count", 0)
        deadline = state.get("knowledge_deadline")
        elapsed = (
            round((time.monotonic() - (deadline - 180.0)) * 1000)
            if isinstance(deadline, float)
            else 0
        )
        valid_budget = (
            len(actual_tool_messages) <= 3
            and physical <= 6
            and isinstance(model_count, int)
            and 0 <= model_count <= 4
            and 0 <= elapsed <= 180_000
        )
        attempts = ResearchAttempts(
            logical_searches=min(3, len(actual_tool_messages)),
            physical_searches=min(6, physical),
            model_calls=model_count
            if isinstance(model_count, int) and 0 <= model_count <= 4
            else 0,
        )
        mapped = tuple(
            registry.evidence[item]
            for item in result.cited_evidence_ids
            if registry is not None and item in registry.evidence
        )
        model_evidence_valid = not result.evidence or result.evidence == mapped
        model_snapshot_valid = result.snapshot_id is None or (
            registry is not None and result.snapshot_id == registry.snapshot_id
        )
        result = result.model_copy(
            update={
                "attempts": attempts,
                "elapsed_ms": min(180_000, max(0, elapsed)),
                "evidence": mapped if model_evidence_valid else result.evidence,
                "snapshot_id": (
                    registry.snapshot_id
                    if model_snapshot_valid and registry is not None
                    else result.snapshot_id
                ),
            }
        )
        if not valid_budget:
            reason = (
                "budget_searches" if len(actual_tool_messages) > 3
                else "budget_physical" if physical > 6
                else "budget_model_calls" if not isinstance(model_count, int) or not 0 <= model_count <= 4
                else "budget_elapsed"
            )
            result = _invalid_result(result, category=reason)
        validated = validate_research_result(
            result,
            messages if isinstance(messages, Sequence) else (),
            inspected_visual_keys=(
                self.visual_cache.consumed_keys if self.visual_cache is not None else ()
            ),
        )
        safe_reason = (
            validated.termination_reason
            if validated.termination_reason
            in {
                "completed",
                "invalid_evidence_result",
                "stopped",
                "no_evidence",
                "reported_failure",
            }
            else "other"
        )
        _LOGGER.info(
            "knowledge research result status=%s reason=%s searches=%s model_calls=%s",
            validated.status,
            safe_reason,
            validated.attempts.logical_searches,
            validated.attempts.model_calls,
        )
        return {"structured_response": validated}


def create_knowledge_middleware(
    visual_cache: EphemeralVisualCache | None = None,
) -> list[object]:
    """Pinned official call limits and private monotonic clock; visuals remain gated."""
    return [
        KnowledgeDeadlineMiddleware(visual_cache),
        ModelCallLimitMiddleware(run_limit=4, exit_behavior="end"),
        ToolCallLimitMiddleware(run_limit=3, exit_behavior="end"),
        KnowledgeEvidenceValidationMiddleware(visual_cache),
    ]
