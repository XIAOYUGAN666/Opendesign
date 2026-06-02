from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from langchain_core.tools import BaseTool

KnowledgeRetrievalType = Literal["vector", "graph", "hybrid", "api"]
KnowledgeStatus = Literal["relevant", "irrelevant", "no_index", "no_hits", "error"]


@dataclass(frozen=True, slots=True)
class KnowledgeSourceDescriptor:
    id: str
    name: str
    description: str
    tool: BaseTool
    domain_terms: tuple[str, ...] = ()
    requires_flag: str | None = None
    retrieval_type: KnowledgeRetrievalType = "vector"
    answer_policy: str = (
        "Use only retrieved evidence from this source. Cite source citations when "
        "available. If the evidence is insufficient, say so instead of guessing."
    )
    rewrite_suffix: str = ""
    enabled_by_default: bool = True
    default_k: int = 5
    metadata: dict[str, Any] = field(default_factory=dict)

    def is_enabled_for_state(self, state: dict[str, Any]) -> bool:
        if self.requires_flag is None:
            return self.enabled_by_default
        return bool(state.get(self.requires_flag, False))

    def matches_text(self, text: str) -> bool:
        normalized = text.lower()
        return any(term.lower() in normalized for term in self.domain_terms if term)


def _message_text(message: Any) -> str:
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if text:
                    parts.append(str(text))
            elif item is not None:
                parts.append(str(item))
        return "\n".join(parts)
    return str(content or "")


def latest_user_text(messages: Sequence[Any]) -> str:
    for message in reversed(messages):
        message_type = getattr(message, "type", "")
        role = getattr(message, "role", "")
        if message_type in {"human", "user"} or role in {"human", "user"}:
            return _message_text(message).strip()
    return ""


class KnowledgeSourceRegistry:
    def __init__(self, sources: Iterable[KnowledgeSourceDescriptor] = ()) -> None:
        self._sources = list(sources)

    @property
    def sources(self) -> list[KnowledgeSourceDescriptor]:
        return list(self._sources)

    @property
    def tools(self) -> list[BaseTool]:
        return [source.tool for source in self._sources]

    @property
    def tool_ids(self) -> set[int]:
        return {id(source.tool) for source in self._sources}

    def get(self, source_id: str) -> KnowledgeSourceDescriptor | None:
        for source in self._sources:
            if source.id == source_id:
                return source
        return None

    def by_tool_name(self, tool_name: str) -> KnowledgeSourceDescriptor | None:
        for source in self._sources:
            if str(getattr(source.tool, "name", "") or "") == tool_name:
                return source
        return None

    def selected(self, source_ids: Sequence[str]) -> list[KnowledgeSourceDescriptor]:
        return [
            source
            for source_id in source_ids
            if (source := self.get(str(source_id))) is not None
        ]

    def select_for_messages(
        self,
        *,
        messages: Sequence[Any],
        state: dict[str, Any],
    ) -> list[KnowledgeSourceDescriptor]:
        text = latest_user_text(messages)
        if not text:
            return []
        return [
            source
            for source in self._sources
            if source.is_enabled_for_state(state) and source.matches_text(text)
        ]


def parse_knowledge_tool_payload(
    content: str,
    *,
    max_vector_distance: float = 1.0,
) -> dict[str, Any]:
    try:
        payload = json.loads(content)
    except json.JSONDecodeError as exc:
        return {
            "status": "error",
            "query": None,
            "hits": [],
            "error": f"无法解析知识检索结果: {exc}",
            "answer_policy": None,
        }
    if not isinstance(payload, dict):
        return {
            "status": "error",
            "query": None,
            "hits": [],
            "error": "知识检索结果格式无效",
            "answer_policy": None,
        }

    raw_status = str(payload.get("status") or "error")
    raw_hits = payload.get("hits")
    hits = raw_hits if isinstance(raw_hits, list) else []
    usable_hits = [
        hit
        for hit in hits
        if isinstance(hit, dict)
        and str(hit.get("content") or "").strip()
        and str(hit.get("citation") or "").strip()
        and _score_is_usable(hit.get("score"), max_vector_distance)
    ]

    if raw_status == "ready":
        status: KnowledgeStatus = "relevant" if usable_hits else "irrelevant"
    elif raw_status in {"no_index", "no_hits", "error"}:
        status = raw_status  # type: ignore[assignment]
    else:
        status = "error"

    return {
        "status": status,
        "query": payload.get("query"),
        "hits": usable_hits,
        "error": payload.get("error")
        or (None if raw_status in {"ready", "no_hits", "no_index", "error"} else raw_status),
        "answer_policy": payload.get("answer_policy"),
    }


def _score_is_usable(score: Any, max_vector_distance: float) -> bool:
    if score is None:
        return True
    try:
        return float(score) <= max_vector_distance
    except (TypeError, ValueError):
        return True
