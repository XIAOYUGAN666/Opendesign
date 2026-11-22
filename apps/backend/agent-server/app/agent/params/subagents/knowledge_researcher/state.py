"""Private research state and its bounded native task output."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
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
    ui: NotRequired[Annotated[list[AnyUIMessage], ui_message_reducer]]


class InvestigationState(AgentState):
    research_items: NotRequired[Annotated[tuple[dict, ...], PrivateStateAttr]]


@dataclass
class ResearchRun:
    authority: KnowledgeSearchClient
    request: ResearchOpenRequest
    limits: KnowledgeResearchLimits = LIMITS
    decision_model: BaseChatModel | None = None
    rounds: int = 0
    tokens: int = 0
    stop_reason: str = ""
    observed_tools: dict[str, set[str]] = field(default_factory=dict)
    supporting_items: dict[str, str] = field(default_factory=dict)
    calculations: dict[str, dict] = field(default_factory=dict)

    def __post_init__(self):
        self._snapshot: PublicationSnapshotView | None = None
        self._refresh_lock = asyncio.Lock()
        self.deadline = asyncio.get_running_loop().time() + self.limits.investigation_seconds
        self.evidence = EvidenceSession(self.authority, self.snapshot, self.request.correlation, refresh=self.refresh)

    @property
    def correlation(self) -> SafeSearchCorrelation:
        return self.request.correlation

    async def snapshot(self) -> PublicationSnapshotView:
        async with self._refresh_lock:
            if self._snapshot is None or self._snapshot.expires_at <= datetime.now(UTC):
                self._snapshot = await self.authority.open_publication_snapshot(self.request)
            return self._snapshot

    async def refresh(self) -> PublicationSnapshotView:
        async with self._refresh_lock:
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
