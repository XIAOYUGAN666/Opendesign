from __future__ import annotations

from app.agent.harness.events import (
    HARNESS_EVENT_SCHEMA_VERSION,
    HarnessEventBuilder,
    redact_mapping,
    summarize_value,
)


def test_event_builder_assigns_required_fields_and_sequence():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    first = builder.build(
        "run.started",
        node_name="agent",
        status="started",
        input_summary={"message_count": 1},
    )
    second = builder.build("run.finished", status="success")

    assert first["schema_version"] == HARNESS_EVENT_SCHEMA_VERSION
    assert first["thread_id"] == "thread-1"
    assert first["run_id"] == "run-1"
    assert first["graph_id"] == "agent"
    assert first["event_type"] == "run.started"
    assert first["sequence"] == 1
    assert first["metadata"]["kernel_mode"] == "shadow"
    assert second["sequence"] == 2
    assert second["parent_event_id"] == first["event_id"]


def test_redact_mapping_removes_secret_values():
    redacted = redact_mapping(
        {
            "api_key": "sk-test",
            "token": "secret-token",
            "nested": {"password": "pw", "safe": "visible"},
        }
    )

    assert redacted["api_key"] == "<redacted>"
    assert redacted["token"] == "<redacted>"
    assert redacted["nested"]["password"] == "<redacted>"
    assert redacted["nested"]["safe"] == "visible"


def test_summarize_value_keeps_large_payloads_bounded():
    summary = summarize_value({"text": "A" * 5000})

    assert summary["type"] == "dict"
    assert summary["truncated"] is True
    assert summary["size"] > 1000
    assert "preview" in summary
