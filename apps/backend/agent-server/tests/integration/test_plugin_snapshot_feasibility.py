"""P01 interface evidence, not a claim that product scopes are implemented."""

import pytest
from tests.support.plugin_system_probe import run_snapshot_probe


@pytest.mark.asyncio
async def test_same_thread_next_message():
    result = await run_snapshot_probe("A")
    a, b = result["a"], result["b"]
    assert a["ordinary_configuration"] == {"units": "mm"}
    assert b["configuration_revision"] == 2
    assert a["logical_run_id"] != b["logical_run_id"]
    assert not b["has_disabled_plugin"]
    assert result["admission_factory_checkpoint_match"]


@pytest.mark.asyncio
async def test_hitl_resume_keeps_scope():
    result = await run_snapshot_probe("B")
    assert result["resumed"]["logical_run_id"] == result["a"]["logical_run_id"]
    assert (
        result["resumed_factory"]["physical_run_id"] != result["a"]["physical_run_id"]
    )
    assert result["resumed"]["ordinary_configuration"] == {"units": "mm"}
    assert result["paused_references"] == 1
    assert result["dispatch_count"] == 1
    assert result["final_references"] == 0
    assert (
        result["resumed_factory"]["physical_run_id"]
        == result["resumed"]["transport_run_id"]
    )
    assert result["resumed_factory"]["logical_run_id"] == result["a"]["logical_run_id"]


@pytest.mark.asyncio
async def test_concurrent_disable_retains_old_resource():
    result = await run_snapshot_probe("C")
    assert result["old_resource_stopped"] is False
    assert result["a"]["has_disabled_plugin"] is True
    assert result["b"]["has_disabled_plugin"] is False
    assert result["a"]["ordinary_configuration"] == {"units": "mm"}
    assert result["maintenance_while_active"] == "busy"
    assert result["final_references"] == 0


@pytest.mark.asyncio
async def test_nested_ordinary_configuration_is_frozen():
    result = await run_snapshot_probe("ordinary-config")
    assert result["a"]["ordinary_configuration"] == {
        "units": "mm",
        "nested": {"precision": [3]},
    }
    assert result["b"]["ordinary_configuration"] == {
        "units": "m",
        "nested": {"precision": [9]},
    }
    assert result["a"]["configuration_revision"] == 1
    assert result["b"]["configuration_revision"] == 2
    assert result.get("resumed_factory_configuration") == {
        "units": "mm",
        "nested": {"precision": [3]},
    }


@pytest.mark.asyncio
async def test_resource_configuration_does_not_restart_active_provider():
    result = await run_snapshot_probe("pending-resource")
    assert result["old_resource_stopped"] is False
    assert result["new_resource_request"] == "resourceNotReady"
    assert result["new_request_dispatches"] == 0
    assert result["pending_apply"] is False
    assert result["effective_resource_revision"] == 2


@pytest.mark.asyncio
async def test_rejected_admission_releases_only_its_reference():
    result = await run_snapshot_probe("reject")
    assert result["rejection_status"] == 409
    assert result["references_before_reject"] == result["references_after_reject"] == 1
    assert result["candidate_reference_released"] is True
    assert result["dispatch_count"] == 1
    assert result["final_references"] == 0
    assert result["reserved_field_status"] == 422


@pytest.mark.asyncio
async def test_terminal_success_error_cancel_and_hitl_release_correctly():
    result = await run_snapshot_probe("terminal-state")
    assert result["success"]["references"] == 0
    assert result["error"]["references"] == 0
    assert result["cancel"]["references"] == 0
    assert result["hitl"]["references"] == 1
    assert result["hitl"]["factory_exited"] is True


@pytest.mark.asyncio
async def test_new_admission_and_maintenance_are_mutually_exclusive():
    result = await run_snapshot_probe("maintenance-race")
    assert result["maintenance_first_admission_status"] == 409
    assert result["admission_first_maintenance"] == "busy"
    assert result["dispatch_count"] == 1
    assert result["final_references"] == 0


@pytest.mark.asyncio
async def test_queued_admission_precedes_factory_and_configuration_save():
    result = await run_snapshot_probe("A")
    assert result.get("queued_before_factory") is True
    assert result.get("queued_configuration") == {"units": "m"}


@pytest.mark.asyncio
async def test_introspection_preserves_topology_without_new_scopes_or_connections():
    result = await run_snapshot_probe("A")
    assert result.get("same_topology") is True
    assert result.get("inspection_reference_delta") == 0
    assert result.get("inspection_mcp_connection_delta") == 0


@pytest.mark.asyncio
async def test_all_allowed_http_entries_carry_reference_and_reject_injection():
    result = await run_snapshot_probe("A")
    assert result.get("allowed_entries") == {
        "runs",
        "runs/stream",
        "runs/wait",
        "commands",
    }
    assert result.get("reserved_field_rejected") == [True, True, True, True]
