from __future__ import annotations

from typing import NotRequired

from langchain.agents.middleware import AgentState


class ApprovalMiddlewareState(AgentState):
    """Checkpointed, server-issued permission data only."""

    effective_run_context: NotRequired[dict[str, object]]
    pending_permission_actions: NotRequired[list[dict[str, object]]]
    permission_evaluations: NotRequired[list[dict[str, object]]]
    execution_permits: NotRequired[list[dict[str, object]]]
    thread_approval_grants: NotRequired[list[dict[str, object]]]
    review_attempts: NotRequired[list[dict[str, object]]]
    workspace_draft: NotRequired[dict[str, object] | None]
