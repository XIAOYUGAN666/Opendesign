from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Iterable, Mapping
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
from langsmith.run_helpers import tracing_context
from openai import APIError
from pydantic import ValidationError

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.observability import (
    emit_visual_event,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeSearchArtifact,
)
from app.agent.params.subagents.knowledge_researcher.visuals import visual_cache

_SAFE_FAILURE = "知识库检索暂不可用，请稍后重试。"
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

    def __init__(self) -> None:
        self.visual_cache = visual_cache

    def before_agent(
        self, state: Mapping[str, object], runtime: object
    ) -> dict[str, float]:
        del runtime
        deadline = state.get("knowledge_deadline")
        return {
            "knowledge_deadline": deadline
            if isinstance(deadline, float)
            else time.time() + 180.0
        }

    async def awrap_model_call(self, request, handler):
        state = request.state if isinstance(request.state, Mapping) else {}
        deadline = state.get("knowledge_deadline")
        if not isinstance(deadline, float) or deadline <= time.time():
            if self.visual_cache is not None:
                self.visual_cache.clear()
            return AIMessage(content=_SAFE_FAILURE)
        # Parallel first searches can finish before a snapshot is pinned by
        # another tool message. Keep API snapshot consistency at the next model
        # boundary without restoring the retired research-result validator.
        try:
            search_artifacts(request.messages)
        except KnowledgeSearchClientError:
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
                labels = self.visual_cache.labels(tool_call_id)
                if len(labels) != len(parts):
                    raise ValueError("unmapped visual input")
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
        except TimeoutError:
            _LOGGER.warning("knowledge search call failed category=request_timeout")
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
        if (
            not isinstance(message, ToolMessage)
            or message.name != "search_knowledge"
            or message.status == "error"
        ):
            continue
        try:
            artifact = KnowledgeSearchArtifact.model_validate(message.artifact)
        except ValidationError:
            raise KnowledgeSearchClientError("internal_failure") from None
        if snapshot is not None and snapshot != artifact.snapshot_id:
            raise KnowledgeSearchClientError("snapshot_unstable")
        snapshot = artifact.snapshot_id
        artifacts.append(artifact)
    return tuple(artifacts)


def create_knowledge_middleware() -> list[object]:
    return [
        KnowledgeDeadlineMiddleware(),
        ModelCallLimitMiddleware(run_limit=4, exit_behavior="end"),
        ToolCallLimitMiddleware(run_limit=3, exit_behavior="end"),
    ]
