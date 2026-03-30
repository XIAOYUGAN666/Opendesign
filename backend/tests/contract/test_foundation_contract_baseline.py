import asyncio

from app.api._schemas import error_response, success_response
from app.runtime.event_stream import EVENT_STREAM
from app.tools.gateway import TOOL_GATEWAY


def test_foundation_api_response_baseline_fields() -> None:
    ok_payload = success_response(data={"thread_id": "th_1"}, trace_id="trace_1").model_dump()
    assert {"success", "data", "error", "trace_id"}.issubset(ok_payload.keys())
    assert ok_payload["success"] is True
    assert ok_payload["data"]["thread_id"] == "th_1"

    error_payload = error_response(
        code="NON_RETRYABLE_VALIDATION",
        message="invalid input",
        retryable=False,
        details={"field": "message"},
        trace_id="trace_2",
    ).model_dump()
    assert {"success", "data", "error", "trace_id"}.issubset(error_payload.keys())
    assert error_payload["success"] is False
    assert error_payload["error"]["code"] == "NON_RETRYABLE_VALIDATION"


def test_foundation_event_envelope_baseline_fields() -> None:
    EVENT_STREAM.reset_for_tests()
    event = EVENT_STREAM.publish(
        event_type="tool_call.started",
        thread_id="th_contract",
        run_id="run_contract",
        trace_id="trace_contract",
        payload={"tool_name": "web_research"},
    )

    required = {"event_seq", "event_type", "thread_id", "run_id", "trace_id", "timestamp", "payload"}
    assert required.issubset(set(event.keys()))
    assert event["event_type"] == "tool_call.started"


def test_foundation_tool_gateway_baseline_fields() -> None:
    result = asyncio.run(
        TOOL_GATEWAY.execute(
            server="local_rfem",
            tool="analyze_beam",
            args={
                "span_m": 6.0,
                "load_kn_per_m": 8.0,
                "section_width_mm": 120.0,
                "section_height_mm": 300.0,
            },
            mcp_servers={},
        )
    )

    required = {"server", "tool", "status", "tool_source", "data"}
    assert required.issubset(set(result.keys()))
    assert result["tool_source"] in {"mcp_local", "mcp_remote"}
    assert result["status"] == "ok"
