from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Iterable, Mapping, Sequence
from typing import Annotated, NotRequired
from uuid import uuid4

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
from langsmith.run_helpers import tracing_context
from openai import APIError
from pydantic import ValidationError

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.observability import (
    emit_visual_event,
)
from app.agent.params.subagents.knowledge_researcher.page_claims import (
    citation_page_claims_match,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeResearchDraft,
    KnowledgeResearchResult,
    KnowledgeSearchArtifact,
    KnowledgeSource,
    source_id_for,
)
from app.agent.params.subagents.knowledge_researcher.visuals import EphemeralVisualCache
from app.agent.params.middleware.runtime.model import invoke_without_streaming

_CITATION_RE = re.compile(r"\[([0-9a-f]{64}:[A-Za-z0-9_-]+)\]")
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
    knowledge_deadline: NotRequired[Annotated[float, PrivateStateAttr]]


class KnowledgeDeadlineMiddleware(AgentMiddleware):
    """A private persisted cutoff; approval resume must not reset the budget."""

    state_schema = KnowledgeDeadlineState

    def __init__(self, visual_cache: EphemeralVisualCache | None = None) -> None:
        self.visual_cache = visual_cache

    def before_agent(
        self, state: Mapping[str, object], runtime: object
    ) -> dict[str, float]:
        del state, runtime
        return {"knowledge_deadline": time.time() + 180.0}

    async def awrap_model_call(self, request, handler):
        state = request.state if isinstance(request.state, Mapping) else {}
        deadline = state.get("knowledge_deadline")
        if not isinstance(deadline, float) or deadline <= time.time():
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
                artifacts = search_artifacts(request.messages)
                snapshot = artifacts[0].snapshot_id if artifacts else None
                labels = tuple(source_id_for(snapshot, part.evidence_key) for part in parts) if snapshot else ()
                available = {source.source_id for artifact in artifacts for source in artifact.sources}
                if len(labels) != len(parts) or any(label not in available for label in labels):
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
            async with asyncio.timeout(max(0.0, deadline - time.time())):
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
        except APIError as error:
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
        if not isinstance(deadline, float) or deadline <= time.time():
            if self.visual_cache is not None:
                self.visual_cache.clear()
            return ToolMessage(
                content=_SAFE_FAILURE,
                tool_call_id=request.tool_call["id"],
                name="search_knowledge",
                status="error",
            )
        try:
            async with asyncio.timeout(max(0.0, deadline - time.time())):
                return await handler(request)
        except (TimeoutError, KnowledgeSearchClientError) as error:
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


def search_artifacts(messages: Iterable[object]) -> tuple[KnowledgeSearchArtifact, ...]:
    """Read authoritative search artifacts, excluding real failed tool results."""
    artifacts = []
    snapshot = None
    for message in messages:
        if not isinstance(message, ToolMessage) or message.name != "search_knowledge" or message.status == "error":
            continue
        try:
            artifact = KnowledgeSearchArtifact.model_validate(message.artifact)
        except ValidationError:
            raise KnowledgeSearchClientError("internal_failure") from None
        if snapshot is not None and snapshot != artifact.snapshot_id:
            raise KnowledgeSearchClientError("snapshot_unstable")
        if any(source.search_tool_call_id != message.tool_call_id for source in artifact.sources):
            raise KnowledgeSearchClientError("internal_failure")
        snapshot = artifact.snapshot_id
        artifacts.append(artifact)
    return tuple(artifacts)


def _failed_result(category: str = "evidence_contract") -> KnowledgeResearchResult:
    _LOGGER.warning("knowledge research validation failed category=%s", category)
    return KnowledgeResearchResult(outcome="failed", summary=_SAFE_FAILURE,
        cited_source_ids=(), sources=(), limitations=("知识库证据未通过验证。",))


def validate_research_result(
    draft: KnowledgeResearchDraft,
    messages: Sequence[object],
    *, inspected_visual_keys: Iterable[str] = (),
) -> KnowledgeResearchResult:
    try:
        artifacts = search_artifacts(messages)
    except KnowledgeSearchClientError as error:
        return _failed_result(error.code)
    sources: dict[str, KnowledgeSource] = {}
    limitations = list(draft.limitations)
    for artifact in artifacts:
        limitations.extend(artifact.limitations)
        for source in artifact.sources:
            prior = sources.get(source.source_id)
            # Query branches/MIME and the search invocation are not document identity.
            exclude = {"retrieval_branches", "mime_type", "search_tool_call_id"}
            if prior is not None and prior.model_dump(exclude=exclude) != source.model_dump(exclude=exclude):
                return _failed_result("conflicting_source")
            sources.setdefault(source.source_id, source)
    failed_searches = any(isinstance(message, ToolMessage) and message.name == "search_knowledge"
                          and message.status == "error" for message in messages)
    if not sources:
        if not artifacts or failed_searches or draft.cited_source_ids:
            return _failed_result("retrieval_failed")
        return KnowledgeResearchResult(outcome="no_evidence",
            summary="知识库中未找到可引用的证据，无法给出可靠结论。",
            cited_source_ids=(), sources=(), limitations=("没有可引用证据。",))
    found = tuple(dict.fromkeys(_CITATION_RE.findall(draft.summary)))
    if not found or found != draft.cited_source_ids or any(key not in sources for key in found):
        return _failed_result()
    if not citation_page_claims_match(draft.summary, sources):
        return _failed_result("page_claim")
    cited_sources = tuple(sources[key] for key in found)
    if _VISUAL_CLAIM_RE.search(draft.summary) and not any(
        source.has_visual and source.evidence_key in set(inspected_visual_keys) for source in cited_sources
    ):
        return _failed_result("visual_claim")
    if failed_searches:
        limitations.append("部分检索未完成。")
    return KnowledgeResearchResult(outcome="answered", summary=draft.summary,
        cited_source_ids=found, sources=cited_sources,
        limitations=tuple(dict.fromkeys(limitations)))


class KnowledgeEvidenceValidationMiddleware(AgentMiddleware):
    def __init__(self, visual_cache: EphemeralVisualCache | None = None) -> None:
        self.visual_cache = visual_cache

    async def awrap_model_call(self, request, handler) -> ModelResponse:
        # This child is registered with ToolStrategy(KnowledgeResearchDraft).
        # That trusted configuration, known before invocation, defines the hold.
        response = await invoke_without_streaming(request, handler)
        ai = next((m for m in response.result if isinstance(m, AIMessage)), None)
        if ai is None:
            raise ValueError("knowledge model returned no AI message")
        structured_calls = [call for call in ai.tool_calls if call["name"] == "KnowledgeResearchDraft"]
        if response.structured_response is None and ai.tool_calls and not structured_calls:
            return response  # Ordinary tool observations are process output.
        raw = response.structured_response
        try:
            draft = KnowledgeResearchDraft.model_validate(raw)
        except ValidationError:
            validated = _failed_result("model_contract")
        else:
            update = self.after_agent({**request.state, "structured_response": draft,
                "messages": request.messages,
                # after_model has not counted this invocation yet.
                "run_model_call_count": request.state.get("run_model_call_count", 0) + 1}, None)
            validated = update["structured_response"]
        safe_draft = KnowledgeResearchDraft(summary=validated.summary,
            cited_source_ids=validated.cited_source_ids, limitations=validated.limitations)
        cleaned = []
        for message in response.result:
            if isinstance(message, AIMessage):
                calls = [{**call, "args": safe_draft.model_dump(mode="json")}
                         for call in message.tool_calls if call["name"] == "KnowledgeResearchDraft"]
                cleaned.append(message.model_copy(update={"id": message.id or str(uuid4()),
                    "content": validated.summary, "additional_kwargs": {},
                    "tool_calls": calls, "invalid_tool_calls": []}))
            elif isinstance(message, ToolMessage):
                cleaned.append(message.model_copy(update={"content": "Knowledge result validated.", "artifact": None}))
        return ModelResponse(result=cleaned, structured_response=validated)

    def after_agent(self, state: Mapping[str, object], runtime: object) -> dict[str, KnowledgeResearchResult]:
        del runtime
        messages = state.get("messages", ())
        messages = messages if isinstance(messages, Sequence) else ()
        raw = state.get("structured_response")
        try:
            draft = KnowledgeResearchDraft.model_validate(raw)
        except ValidationError:
            # A previously validated result is the same business output, not a second channel.
            if isinstance(raw, KnowledgeResearchResult):
                draft = KnowledgeResearchDraft(summary=raw.summary,
                    cited_source_ids=raw.cited_source_ids, limitations=raw.limitations)
            else:
                return {"structured_response": _failed_result("model_contract")}
        try:
            artifacts = search_artifacts(messages)
        except KnowledgeSearchClientError:
            return {"structured_response": _failed_result("artifact_contract")}
        search_count = sum(isinstance(message, ToolMessage) and message.name == "search_knowledge" for message in messages)
        model_count = state.get("run_model_call_count", 0)
        deadline = state.get("knowledge_deadline")
        if (search_count > 3 or sum(artifact.physical_attempts for artifact in artifacts) > 6
                or type(model_count) is not int or not 0 <= model_count <= 4
                or (isinstance(deadline, float) and deadline < time.time())):
            return {"structured_response": _failed_result("budget")}
        result = raw if isinstance(raw, KnowledgeResearchResult) else validate_research_result(draft, messages,
            inspected_visual_keys=self.visual_cache.consumed_keys if self.visual_cache else ())
        _LOGGER.info("knowledge research result outcome=%s searches=%s model_calls=%s",
                     result.outcome, search_count, model_count)
        return {"structured_response": result}


def create_knowledge_middleware(
    visual_cache: EphemeralVisualCache | None = None,
) -> list[object]:
    """Official call limits and private persisted deadline; visuals remain gated."""
    return [
        KnowledgeEvidenceValidationMiddleware(visual_cache),
        KnowledgeDeadlineMiddleware(visual_cache),
        ModelCallLimitMiddleware(run_limit=4, exit_behavior="end"),
        ToolCallLimitMiddleware(run_limit=3, exit_behavior="end"),
    ]
