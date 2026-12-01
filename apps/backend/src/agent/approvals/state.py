from __future__ import annotations

from typing import Annotated, NotRequired

from langchain.agents.middleware import AgentState
from langchain.agents.middleware.types import OmitFromInput


class ApprovalMiddlewareState(AgentState):
    collaboration_approval_resume: NotRequired[str | None]
    """Checkpointed, server-issued permission data only."""

    effective_run_context: NotRequired[Annotated[dict[str, object], OmitFromInput]]
    pending_permission_actions: NotRequired[
        Annotated[list[dict[str, object]], OmitFromInput]
    ]
    permission_evaluations: NotRequired[
        Annotated[list[dict[str, object]], OmitFromInput]
    ]
    execution_permits: NotRequired[Annotated[list[dict[str, object]], OmitFromInput]]
    thread_approval_grants: NotRequired[
        Annotated[list[dict[str, object]], OmitFromInput]
    ]
    review_attempts: NotRequired[Annotated[list[dict[str, object]], OmitFromInput]]
    workspace_draft: NotRequired[Annotated[dict[str, object] | None, OmitFromInput]]
