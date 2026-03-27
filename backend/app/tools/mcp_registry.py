from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from app.tools.adapters.neo4j_adapter import query_code
from app.tools.adapters.rfem_adapter import analyze_beam

LocalTool = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]


@dataclass(slots=True)
class MCPRegistry:
    local_tools: dict[tuple[str, str], LocalTool]

    def resolve_local_tool(self, server: str, tool: str) -> LocalTool | None:
        return self.local_tools.get((server, tool))


REGISTRY = MCPRegistry(
    local_tools={
        ("local_rfem", "analyze_beam"): analyze_beam,
        ("local_neo4j", "query_code"): query_code,
    }
)
