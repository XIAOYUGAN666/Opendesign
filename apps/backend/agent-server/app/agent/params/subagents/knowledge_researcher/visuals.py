"""Keep image bytes scoped to one child invocation, including cancellation."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
import base64

from app.agent.params.subagents.knowledge_researcher.config import LIMITS
from app.agent.params.subagents.knowledge_researcher.schemas import VisualPart


@dataclass(slots=True)
class _VisualSession:
    by_tool_call: dict[str, tuple[VisualPart, ...]] = field(default_factory=dict)
    consumed_keys: set[str] = field(default_factory=set)


class EphemeralVisualCache:
    """Context-local image bytes, never copied into graph state or messages."""

    def __init__(self) -> None:
        self._current: ContextVar[_VisualSession | None] = ContextVar(
            "knowledge_visual_session", default=None
        )

    @property
    def _by_tool_call(self) -> dict[str, tuple[VisualPart, ...]]:
        session = self._current.get()
        return session.by_tool_call if session is not None else {}

    @property
    def consumed_keys(self) -> frozenset[str]:
        session = self._current.get()
        return frozenset(session.consumed_keys) if session is not None else frozenset()

    def activate(self) -> Token[_VisualSession | None]:
        if self._current.get() is not None:
            raise RuntimeError("nested knowledge visual invocation")
        return self._current.set(_VisualSession())

    def deactivate(self, token: Token[_VisualSession | None]) -> None:
        self.clear()
        self._current.reset(token)

    def put(self, tool_call_id: str, parts: tuple[VisualPart, ...]) -> None:
        session = self._current.get()
        if not parts:
            return
        if session is None:
            raise ValueError("private visual scope unavailable")
        if tool_call_id in session.by_tool_call or len(session.by_tool_call) >= 3:
            raise ValueError("visual cache limit")
        all_parts = [
            part for existing in session.by_tool_call.values() for part in existing
        ] + list(parts)
        if (
            len(all_parts) > LIMITS.max_visual_count
            or sum(len(base64.b64decode(part.data_base64)) for part in all_parts)
            > LIMITS.max_visual_bytes_total
        ):
            raise ValueError("visual cache budget")
        session.by_tool_call[tool_call_id] = parts

    def peek(self, tool_call_id: str) -> tuple[VisualPart, ...]:
        return self._by_tool_call.get(tool_call_id, ())

    def take(self, tool_call_id: str) -> tuple[VisualPart, ...]:
        session = self._current.get()
        if session is None:
            return ()
        parts = session.by_tool_call.pop(tool_call_id, ())
        session.consumed_keys.update(part.evidence_key for part in parts)
        return parts

    def clear(self) -> None:
        session = self._current.get()
        if session is not None:
            session.by_tool_call.clear()
            session.consumed_keys.clear()

    def __repr__(self) -> str:
        return "EphemeralVisualCache(redacted)"


visual_cache = EphemeralVisualCache()


@contextmanager
def private_visual_session():
    """Private bytes only; entered by the registered business tool middleware.

    Graph state/checkpoints cannot hold private images. The official task
    handler owns execution; its wrap_tool_call finally owns byte cleanup.
    """
    token = visual_cache.activate()
    try:
        yield
    finally:
        visual_cache.deactivate(token)
