"""Private research state and its bounded native task output."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from time import perf_counter
from typing import Annotated, NotRequired

from langgraph.graph import MessagesState
from langgraph.graph.ui import AnyUIMessage, ui_message_reducer
from langchain.agents.middleware.types import AgentState, PrivateStateAttr
from langchain_core.language_models.chat_models import BaseChatModel
from app.agent.params.subagents.knowledge_researcher.client import KnowledgeSearchClient
from app.agent.params.subagents.knowledge_researcher.config import LIMITS, KnowledgeResearchLimits

from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    SafeSearchCorrelation,
    PublicationSnapshotView,
    ResearchOpenRequest,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import EvidenceSession
from app.agent.params.subagents.knowledge_researcher.schemas import ResearchItem


class ResearchOutput(MessagesState):
    structured_response: NotRequired[dict[str, object] | None]
    full_knowledge_delivery: NotRequired[dict[str, object] | None]
    ui: NotRequired[Annotated[list[AnyUIMessage], ui_message_reducer]]


class InvestigationState(AgentState):
    research_items: NotRequired[Annotated[tuple[dict, ...], PrivateStateAttr]]
    full_knowledge_delivery: NotRequired[dict[str, object] | None]


@dataclass
class ResearchRun:
    authority: KnowledgeSearchClient
    request: ResearchOpenRequest
    limits: KnowledgeResearchLimits = LIMITS
    decision_model: BaseChatModel | None = None
    audit_model: BaseChatModel | None = None
    capture_review: Callable[[str], Awaitable[None]] | None = None
    delegation: str = ""
    user_request: str = ""
    delivery_review: tuple[str, ...] = ()
    rounds: int = 0
    tokens: int = 0
    stop_reason: str = ""
    observed_tools: dict[str, set[str]] = field(default_factory=dict)
    supporting_items: dict[str, set[str]] = field(default_factory=dict)
    shown_visuals: set[str] = field(default_factory=set)
    calculations: dict[str, dict] = field(default_factory=dict)
    timings: dict[str, tuple[int, float]] = field(default_factory=dict)
    started_at: float = field(default_factory=perf_counter, init=False)
    first_candidate_ms: int | None = field(default=None, init=False)

    def __post_init__(self):
        self._snapshot: PublicationSnapshotView | None = None
        self._refresh_lock = asyncio.Lock()
        self.deadline = asyncio.get_running_loop().time() + self.limits.investigation_seconds
        self.evidence = EvidenceSession(self.authority, self.snapshot, self.request.correlation, refresh=self.refresh)

    @property
    def correlation(self) -> SafeSearchCorrelation:
        return self.request.correlation

    def assignment(self) -> dict[str, str]:
        if not self.user_request:
            return {"user_request": self.delegation}
        return {"user_request": self.user_request, "delegated_context": self.delegation}

    def record_timing(self, phase: str, seconds: float) -> None:
        count, elapsed = self.timings.get(phase, (0, 0.0))
        self.timings[phase] = (count + 1, elapsed + seconds)

    @contextmanager
    def measure(self, phase: str):
        start = perf_counter()
        try:
            yield
        finally:
            self.record_timing(phase, perf_counter() - start)

    async def snapshot(self) -> PublicationSnapshotView:
        async with self._refresh_lock:
            if self._snapshot is None or self._snapshot.expires_at <= datetime.now(UTC):
                with self.measure("snapshot"):
                    self._snapshot = await self.authority.open_publication_snapshot(self.request)
            return self._snapshot

    async def refresh(self) -> PublicationSnapshotView:
        async with self._refresh_lock:
            with self.measure("snapshot"):
                self._snapshot = await self.authority.open_publication_snapshot(self.request)
            return self._snapshot

    def exhausted(self) -> str:
        if self.stop_reason:
            return self.stop_reason
        if asyncio.get_running_loop().time() >= self.deadline:
            return "investigation_timeout"
        if self.tokens >= self.limits.token_budget:
            return "token_limit"
        if self.rounds >= self.limits.rounds:
            return "round_limit"
        return ""

    @staticmethod
    def plan(state: dict) -> tuple[ResearchItem, ...]:
        return tuple(ResearchItem.model_validate(item) for item in state.get("research_items", ()))
