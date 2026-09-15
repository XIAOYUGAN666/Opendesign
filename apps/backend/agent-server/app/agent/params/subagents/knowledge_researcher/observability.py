"""Only aggregate image-call facts are emitted outside the private model span."""

from __future__ import annotations

import base64
import logging
from dataclasses import dataclass
from typing import Literal

from app.agent.params.subagents.knowledge_researcher.schemas import VisualPart

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SafeVisualEvent:
    status: Literal["ok", "error"]
    count: int
    mime_types: tuple[str, ...]
    byte_total: int
    elapsed_ms: int


def emit_visual_event(parts: tuple[VisualPart, ...], *, ok: bool, elapsed_ms: int) -> SafeVisualEvent:
    event = SafeVisualEvent(
        status="ok" if ok else "error",
        count=len(parts),
        mime_types=tuple(sorted({part.mime_type for part in parts})),
        byte_total=sum(len(base64.b64decode(part.data_base64)) for part in parts),
        elapsed_ms=max(0, elapsed_ms),
    )
    _LOGGER.info(
        "knowledge_visual_model status=%s count=%d mime_types=%s byte_total=%d elapsed_ms=%d",
        event.status, event.count, ",".join(event.mime_types),
        event.byte_total, event.elapsed_ms,
    )
    return event
