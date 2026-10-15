"""P02 interface proof; guarded writes are test adapters, not product behavior."""

import pytest

from tests.support.plugin_system_probe import run_approval_probe


@pytest.mark.asyncio
async def test_abandon_pairs_only_undispatched_tool_calls():
    observed = await run_approval_probe("abandon-pending")
    assert observed["dispatch_count"] == 0 and observed["next"] == []
    assert observed["unpaired_tool_call_ids"] == []
    assert observed["execution_claims_deleted"] == 0
    assert observed["retained_claim_count"] >= 2
    assert observed["unrelated_grant_count"] == 1
    assert observed["completed_claim_replay_blocked"]
    assert observed["other_thread_state_unchanged"]
    assert observed["next_message_new_logical_run"]
    assert observed["next_message_run_status"] == "success"


@pytest.mark.asyncio
async def test_cancel_does_not_consume_hitl():
    observed = await run_approval_probe("stop-running")
    assert observed["paused_run_status"] == "success"
    assert observed["cancel_status"] >= 400
    assert observed["cancel_status"] != 403
    assert observed["interrupt_ids_before"] == observed["interrupt_ids_after"]


@pytest.mark.asyncio
async def test_reject_can_continue_model():
    observed = await run_approval_probe("reject")
    assert observed["dispatch_count"] == 0
    assert observed["model_calls_after"] > observed["model_calls_before"]
    assert observed["next"] == []


@pytest.mark.asyncio
async def test_parallel_stop_respond_is_serial():
    observed = await run_approval_probe("stop-respond-race")
    assert len(observed["tool_call_ids"]) == 2
    assert observed["partial_respond_status"] == 422
    assert observed["respond_while_ending_status"] == 409
    assert observed["dispatch_count"] == 0
    assert observed["repeat_end_checkpoint_unchanged"]
    assert observed["end_after_respond_claim_status"] == 409
    assert observed["respond_winner_dispatch_count"] == 2


@pytest.mark.asyncio
async def test_partial_end_blocks_new_message():
    observed = await run_approval_probe("partial-end")
    assert observed["scope_phase"] == "ending" and not observed["new_message_accepted"]
    assert observed["retry_next"] == []
    assert observed["dispatch_count"] == 0


@pytest.mark.asyncio
async def test_runtime_cannot_write_arbitrary_state():
    observed = await run_approval_probe("auth-write")
    assert observed["unrestricted_runtime_update_status"] == 403
    assert observed["guarded_ui_update_status"] == 403
    assert observed["guarded_ui_bulk_initialization_status"] == 403
    assert observed["forged_internal_update_status"] == 403
    # This P02 observation calls the production hook directly. Actual App/SDK
    # state-write denial is covered by test_plugin_task_end.py.
    assert observed["production_ui_ordinary_write_allowed"] is False
    assert observed["production_runtime_allowed"] is False
    assert observed["restricted_write_status"] == 200


@pytest.mark.asyncio
async def test_end_preserves_workspace_draft_owner():
    observed = await run_approval_probe("workspace-draft")
    assert observed["scope_phase"] == "ending"
    assert observed["workspace_draft_retained"]
    assert observed["owner_settlement"] == "busy_public_abandon_missing"
    assert observed["next"] != []
    owner = next(iter(observed["observation"]["owners"].values()))
    assert [call[0] for call in owner["api_calls"]] == ["interrupt_lease"]
    assert "seal_pending_draft" in owner["owner_public_methods"]
    assert "commit_pending_draft" in owner["owner_public_methods"]


@pytest.mark.asyncio
async def test_approve_uses_the_existing_execution_gate():
    observed = await run_approval_probe("approve")
    assert observed["dispatch_count"] == 2
    assert observed["next"] == []
    assert observed["next_task_end_status"] == 200
    assert observed["next_task_cancel_receipt_count"] == 2
    assert observed["next_task_tool_call_ids_reused"]
    assert observed["next_task_unpaired_tool_call_ids"] == []
    assert observed["next_task_total_dispatch_count"] == 2
