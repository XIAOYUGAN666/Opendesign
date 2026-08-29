from __future__ import annotations

import json
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Annotated, NotRequired

from httpx import TransportError
from langchain.agents.middleware import (
    AgentMiddleware,
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
    ToolRetryMiddleware,
    hook_config,
)
from langchain.agents.middleware.types import AgentState, PrivateStateAttr
from langchain_core.messages import ToolMessage
from langgraph.channels.untracked_value import UntrackedValue
from neo4j.exceptions import ServiceUnavailable, SessionExpired, TransientError
from openai import APIConnectionError, APITimeoutError, InternalServerError

from app.agent.params.subagents.knowledge_graph.config import (
    KNOWLEDGE_TOOL_NAMES as _KNOWLEDGE_TOOL_NAMES,
    MAX_EVIDENCE_ITEMS as _MAX_EVIDENCE_ITEMS,
    RUN_DEADLINE_SECONDS as _RUN_DEADLINE_SECONDS,
)
from app.agent.params.subagents.knowledge_graph.schemas import (
    ResearchAttempts,
    ResearchEvidence,
    ResearchResult,
    ToolResult as _ToolResult,
)


class _KnowledgeGraphDeadlineState(AgentState[ResearchResult]):
    knowledge_graph_started_at: NotRequired[
        Annotated[float, UntrackedValue, PrivateStateAttr]
    ]
    knowledge_graph_deadline_at: NotRequired[
        Annotated[float, UntrackedValue, PrivateStateAttr]
    ]


class _KnowledgeGraphDeadlineMiddleware(
    AgentMiddleware[_KnowledgeGraphDeadlineState, None, ResearchResult]
):
    state_schema = _KnowledgeGraphDeadlineState

    def __init__(
        self,
        *,
        deadline_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.deadline_seconds = deadline_seconds
        self._clock = clock

    def before_agent(
        self,
        state: _KnowledgeGraphDeadlineState,
        runtime: object,
    ) -> dict[str, float]:
        started_at = self._clock()
        return {
            "knowledge_graph_started_at": started_at,
            "knowledge_graph_deadline_at": started_at + self.deadline_seconds,
        }

    def _is_expired(self, state: Mapping[str, object]) -> bool:
        deadline_at = state.get("knowledge_graph_deadline_at")
        return isinstance(deadline_at, (int, float)) and self._clock() >= deadline_at

    def _attempts(self, state: Mapping[str, object]) -> ResearchAttempts:
        model_calls = state.get("run_model_call_count", 0)
        tool_calls = state.get("run_tool_call_count", {})
        tool_counts = tool_calls if isinstance(tool_calls, Mapping) else {}
        return ResearchAttempts(
            agent_model_calls=int(model_calls) if isinstance(model_calls, int) else 0,
            cypher_model_calls=int(tool_counts.get("query_knowledge_graph", 0)),
            tool_calls=sum(
                count for count in tool_counts.values() if isinstance(count, int)
            ),
        )

    def _evidence_from_state(
        self,
        state: Mapping[str, object],
    ) -> tuple[list[ResearchEvidence], list[str]]:
        evidence: list[ResearchEvidence] = []
        tools_used: list[str] = []
        messages = state.get("messages", [])
        if not isinstance(messages, Sequence):
            return evidence, tools_used
        for message in messages:
            if not isinstance(message, ToolMessage):
                continue
            if message.name in _KNOWLEDGE_TOOL_NAMES and message.name not in tools_used:
                tools_used.append(message.name)
            if not isinstance(message.content, str):
                continue
            try:
                payload = json.loads(message.content)
            except json.JSONDecodeError:
                continue
            if not isinstance(payload, Mapping):
                continue
            for item in payload.get("evidence", []):
                if not isinstance(item, Mapping):
                    continue
                try:
                    parsed = ResearchEvidence.model_validate(item)
                except ValueError:
                    continue
                if parsed not in evidence:
                    evidence.append(parsed)
                if len(evidence) == _MAX_EVIDENCE_ITEMS:
                    return evidence, tools_used
        return evidence, tools_used

    def _timeout_result(self, state: Mapping[str, object]) -> ResearchResult:
        started_at = state.get("knowledge_graph_started_at", self._clock())
        elapsed_ms = int(
            max(0.0, self._clock() - started_at) * 1000
            if isinstance(started_at, (int, float))
            else 0
        )
        evidence, tools_used = self._evidence_from_state(state)
        return ResearchResult(
            status="timeout",
            answer="Knowledge graph research reached its time limit.",
            evidence=evidence,
            tools_used=tools_used,
            limitations=["The 180-second knowledge graph deadline was reached."],
            termination_reason="deadline_exceeded",
            attempts=self._attempts(state),
            elapsed_ms=elapsed_ms,
        )

    @hook_config(can_jump_to=["end"])
    def before_model(
        self,
        state: _KnowledgeGraphDeadlineState,
        runtime: object,
    ) -> dict[str, object] | None:
        if not self._is_expired(state):
            return None
        return {
            "jump_to": "end",
            "structured_response": self._timeout_result(state),
        }

    @hook_config(can_jump_to=["end"])
    async def abefore_model(
        self,
        state: _KnowledgeGraphDeadlineState,
        runtime: object,
    ) -> dict[str, object] | None:
        return self.before_model(state, runtime)

    def _timeout_tool_message(self, request: object) -> ToolMessage:
        tool_call = request.tool_call
        tool_name = tool_call["name"]
        return ToolMessage(
            content=_ToolResult(
                status="timeout",
                tool=tool_name,
                answer="Knowledge graph research reached its time limit.",
                limitations=["The 180-second knowledge graph deadline was reached."],
                error_code="deadline_exceeded",
            ).model_dump_json(),
            tool_call_id=tool_call["id"],
            name=tool_name,
            status="error",
        )

    def wrap_tool_call(self, request: object, handler: Callable[..., object]) -> object:
        if self._is_expired(request.state):
            return self._timeout_tool_message(request)
        return handler(request)

    async def awrap_tool_call(
        self,
        request: object,
        handler: Callable[..., object],
    ) -> object:
        if self._is_expired(request.state):
            return self._timeout_tool_message(request)
        return await handler(request)

    def after_agent(
        self,
        state: _KnowledgeGraphDeadlineState,
        runtime: object,
    ) -> dict[str, ResearchResult] | None:
        result = state.get("structured_response")
        if not isinstance(result, ResearchResult):
            return None
        started_at = state.get("knowledge_graph_started_at", self._clock())
        elapsed_ms = int(
            max(0.0, self._clock() - started_at) * 1000
            if isinstance(started_at, (int, float))
            else 0
        )
        return {
            "structured_response": result.model_copy(
                update={
                    "attempts": self._attempts(state),
                    "elapsed_ms": elapsed_ms,
                }
            )
        }


def _is_transient_tool_error(error: Exception) -> bool:
    return isinstance(
        error,
        (
            APIConnectionError,
            APITimeoutError,
            InternalServerError,
            ServiceUnavailable,
            SessionExpired,
            TransientError,
            TransportError,
        ),
    )


def _format_retry_failure(error: Exception) -> str:
    return _ToolResult(
        status="unavailable",
        tool="knowledge_graph",
        answer="Knowledge graph retrieval temporarily failed.",
        limitations=[error.__class__.__name__],
        error_code="transient_failure",
    ).model_dump_json()

def _create_middleware() -> list[object]:
    return [
        _KnowledgeGraphDeadlineMiddleware(
            deadline_seconds=_RUN_DEADLINE_SECONDS,
        ),
        ModelCallLimitMiddleware(run_limit=4, exit_behavior="error"),
        ToolCallLimitMiddleware(run_limit=3, exit_behavior="error"),
        *(
            ToolCallLimitMiddleware(
                tool_name=tool_name,
                run_limit=1,
                exit_behavior="error",
            )
            for tool_name in _KNOWLEDGE_TOOL_NAMES
        ),
        ToolRetryMiddleware(
            max_retries=1,
            tools=list(_KNOWLEDGE_TOOL_NAMES),
            retry_on=_is_transient_tool_error,
            on_failure=_format_retry_failure,
            initial_delay=1.0,
            backoff_factor=2.0,
            max_delay=2.0,
            jitter=True,
        ),
    ]

