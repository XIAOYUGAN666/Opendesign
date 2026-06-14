from __future__ import annotations

from typing import Any

from deepagents import DeepAgentState


class OpenDesignCoordinatorState(DeepAgentState, total=False):
    pending_attachments: list[dict[str, Any]]
    attachment_refs: list[dict[str, Any]]
    mcp_snapshot: dict[str, Any]
    selected_model: dict[str, Any]
    model_trace: list[dict[str, Any]]
