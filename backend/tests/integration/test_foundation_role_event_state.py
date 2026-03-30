import asyncio

import pytest
from fastapi import HTTPException

from app.runtime.event_stream import EVENT_STREAM
from app.security.role_guard import RoleContext, UserRole, ensure_role
from app.state.run_state_store import (
    RUN_STATE_STORE,
    CitationRecord,
    RunRecord,
    StepRecord,
    ThreadRecord,
    ToolCallRecord,
)
from app.telemetry.audit import AUDIT_LOGGER


def test_foundation_role_guard_blocks_non_admin() -> None:
    context = RoleContext(user_id="user-a", role=UserRole.user)
    with pytest.raises(HTTPException) as exc_info:
        ensure_role(context=context, required=UserRole.admin)

    assert exc_info.value.status_code == 403


def test_foundation_role_event_state_audit_integration() -> None:
    EVENT_STREAM.reset_for_tests()
    RUN_STATE_STORE.reset_for_tests()
    AUDIT_LOGGER.reset_for_tests()

    async def _exercise() -> None:
        await RUN_STATE_STORE.upsert_thread(
            ThreadRecord(thread_id="th_foundation", owner_user_id="user-admin", title="foundation")
        )
        await RUN_STATE_STORE.upsert_run(
            RunRecord(run_id="run_foundation", thread_id="th_foundation", status="running", trace_id="trace_foundation")
        )
        await RUN_STATE_STORE.append_step(
            StepRecord(
                step_id="step_1",
                run_id="run_foundation",
                seq=1,
                step_type="planning",
                status="running",
                summary="planning stage",
            )
        )
        await RUN_STATE_STORE.append_tool_call(
            ToolCallRecord(
                tool_call_id="tc_1",
                run_id="run_foundation",
                step_id="step_1",
                tool_name="web_research",
                tool_source="mcp_remote",
                status="success",
                input_digest="query=foundation",
                output_digest="ok",
            )
        )
        await RUN_STATE_STORE.append_citation(
            CitationRecord(
                citation_id="ct_1",
                run_id="run_foundation",
                source_type="web_research",
                source_ref="https://example.com",
                snippet="foundation citation",
                confidence=0.9,
            )
        )

    asyncio.run(_exercise())

    event = EVENT_STREAM.publish(
        event_type="step.progress",
        thread_id="th_foundation",
        run_id="run_foundation",
        trace_id="trace_foundation",
        payload={"step": 1},
    )
    assert event["event_seq"] == 1
    assert event["event_type"] == "step.progress"

    audit = AUDIT_LOGGER.write(
        actor_id="admin-1",
        actor_role="admin",
        action="update_model_config",
        target_type="model_config",
        target_id="mc_001",
        result="success",
        trace_id="trace_foundation",
        run_id="run_foundation",
        thread_id="th_foundation",
        details={"changed": ["timeout_seconds"]},
    )
    assert audit["audit_id"].startswith("audit_")

    records = AUDIT_LOGGER.query(trace_id="trace_foundation")
    assert len(records) == 1
    assert records[0]["target_type"] == "model_config"

    thread = asyncio.run(RUN_STATE_STORE.get_thread(thread_id="th_foundation"))
    runs = asyncio.run(RUN_STATE_STORE.list_runs(thread_id="th_foundation"))
    steps = asyncio.run(RUN_STATE_STORE.list_steps(run_id="run_foundation"))
    tool_calls = asyncio.run(RUN_STATE_STORE.list_tool_calls(run_id="run_foundation"))
    citations = asyncio.run(RUN_STATE_STORE.list_citations(run_id="run_foundation"))

    assert thread is not None
    assert len(runs) == 1
    assert len(steps) == 1
    assert len(tool_calls) == 1
    assert len(citations) == 1
