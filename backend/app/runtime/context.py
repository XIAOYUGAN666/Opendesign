from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class RunContext:
    session_id: str
    thread_id: str
    graph_id: str
    model: str
    trace_id: str
    user_id: str | None = None
    mcp_servers: dict[str, dict[str, Any]] = field(default_factory=dict)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)

    def to_configurable(self) -> dict[str, Any]:
        return {
            "thread_id": self.thread_id,
            "graph_id": self.graph_id,
            "model": self.model,
            "trace_id": self.trace_id,
            "user_id": self.user_id,
            "mcp_servers": self.mcp_servers,
            "tool_calls": self.tool_calls,
        }
