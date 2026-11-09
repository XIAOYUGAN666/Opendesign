"""Private research state and its bounded native task output."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, NotRequired
from uuid import UUID

from langgraph.graph import MessagesState
from langgraph.graph.ui import AnyUIMessage, ui_message_reducer

from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    ImageQueryReference,
    SafeSearchCorrelation,
)


@dataclass(frozen=True, slots=True)
class ResearchToolContext:
    context_id: UUID
    correlation: SafeSearchCorrelation
    image: ImageQueryReference | None = None


class ResearchOutput(MessagesState):
    structured_response: NotRequired[dict[str, object] | None]
    ui: NotRequired[Annotated[list[AnyUIMessage], ui_message_reducer]]


class ResearchState(ResearchOutput):
    context_id: NotRequired[str]
    correlation: NotRequired[dict[str, object]]
    image_reference: NotRequired[dict[str, object] | None]
    read_set: NotRequired[list[dict[str, object]]]
    source_text: NotRequired[list[dict[str, object]]]
    visual_references: NotRequired[list[dict[str, object]]]
    evidence_validity: NotRequired[dict[str, object] | None]
    catalog_pages: NotRequired[list[dict[str, object]]]
    gaps: NotRequired[list[str]]
    pass_count: NotRequired[int]
    deadline: NotRequired[float]
    stop_reason: NotRequired[str]
