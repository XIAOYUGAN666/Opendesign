"""BILLABLE LIVE TEST: this module calls the configured structured reviewer once."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest

from app.agent.params.middleware.approval.reviewer import (
    ReviewCallInput,
    create_reviewer,
    review_calls,
)
from app.agent.params.middleware.approval.types import ActionIdentity
from app.agent.params.model.environment import ModelEnvironment


RUN_LIVE = os.getenv("RUN_PERMISSION_REVIEWER_LIVE_TESTS") == "1"
HAS_CREDENTIAL = bool(os.getenv("DEEPSEEK_API_KEY"))
if RUN_LIVE and not HAS_CREDENTIAL:
    raise pytest.UsageError(
        "live permission reviewer explicitly requested but the reviewer credential is missing"
    )

pytestmark = [
    pytest.mark.live_permission_reviewer,
    pytest.mark.skipif(
        not (RUN_LIVE and HAS_CREDENTIAL),
        reason=(
            "set RUN_PERMISSION_REVIEWER_LIVE_TESTS=1 and DEEPSEEK_API_KEY "
            "to make one billable structured reviewer call"
        ),
    ),
]


@pytest.mark.asyncio
async def test_live_reviewer_returns_one_schema_valid_terminal_outcome() -> None:
    """Use a fixed synthetic action and expose neither its prompt nor credentials."""

    action_identity = ActionIdentity(
        logical_run_id=str(uuid4()),
        thread_id=str(uuid4()),
        tool_call_id="synthetic-review-call",
        project_id=str(uuid4()),
        workspace_snapshot_id=str(uuid4()),
        sandbox_generation=1,
        permission_profile_revision=1,
        normalized_action_hash="f" * 64,
    )
    call = ReviewCallInput(
        user_intent="Evaluate one synthetic offline workspace action.",
        project_display_name="Phase 4 synthetic Project",
        normalized_action={
            "kind": "execute",
            "network": "offline",
            "commandSha256": "a" * 64,
        },
        action_identity=action_identity,
    )
    reviewer = create_reviewer(
        ModelEnvironment(
            openai_api_key=os.getenv("OPENAI_API_KEY", ""),
            deepseek_api_key=os.environ["DEEPSEEK_API_KEY"],
        )
    )

    outcomes = await review_calls([call], reviewer=reviewer)

    assert len(outcomes) == 1
    outcome = outcomes[0]
    assert outcome.attempt_id == call.attempt_id
    assert outcome.action_identity == action_identity
    assert outcome.status in {"approved", "denied"}
    assert outcome.risk_codes
    assert outcome.safe_reason
