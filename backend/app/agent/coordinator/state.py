from __future__ import annotations

from deepagents import DeepAgentState


class OpenDesignCoordinatorState(DeepAgentState, total=False):
    mcp_snapshot: dict[str, object]
