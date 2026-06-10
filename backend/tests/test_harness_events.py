from __future__ import annotations

from app.agent.harness.events import (
    HARNESS_EVENT_SCHEMA_VERSION,
    HarnessEventBuilder,
    MAX_PREVIEW_CHARS,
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


def test_event_builder_metadata_cannot_override_kernel_mode():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    event = builder.build(
        "run.started",
        metadata={"kernel_mode": "bad", "source": "caller"},
    )

    assert event["metadata"]["kernel_mode"] == "shadow"
    assert event["metadata"]["source"] == "caller"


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


def test_redact_mapping_catches_normalized_secret_keys_and_nested_values():
    redacted = redact_mapping(
        {
            "OPENAI_API_KEY": "sk-openai",
            "dlubal_api_key": "sk-dlubal",
            "client_secret": "client-secret",
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "internal_token": "internal-token",
            "x-api-key": "x-api-key-secret",
            "nested": [
                {"Authorization": "Bearer header-secret", "safe": "visible"},
                ("Authorization: Bearer tuple-secret", {"password": "pw"}),
                {"Basic set-secret", "visible"},
            ],
        }
    )

    assert redacted["OPENAI_API_KEY"] == "<redacted>"
    assert redacted["dlubal_api_key"] == "<redacted>"
    assert redacted["client_secret"] == "<redacted>"
    assert redacted["access_token"] == "<redacted>"
    assert redacted["refresh_token"] == "<redacted>"
    assert redacted["internal_token"] == "<redacted>"
    assert redacted["x-api-key"] == "<redacted>"
    assert redacted["nested"][0]["Authorization"] == "<redacted>"
    assert redacted["nested"][0]["safe"] == "visible"
    assert redacted["nested"][1][0] == "<redacted>"
    assert redacted["nested"][1][1]["password"] == "<redacted>"
    assert "<redacted>" in redacted["nested"][2]
    assert "visible" in redacted["nested"][2]


def test_summarize_value_keeps_large_payloads_bounded():
    summary = summarize_value({"text": "A" * 5000})

    assert summary["type"] == "dict"
    assert summary["truncated"] is True
    assert summary["size"] > 1000
    assert "preview" in summary


def test_summarize_value_redacts_before_previewing():
    summary = summarize_value(
        {
            "headers": ["Authorization: Bearer preview-secret", "Basic basic-secret"],
            "client_secret": "client-preview-secret",
            "padding": "A" * 5000,
        }
    )

    assert len(summary["preview"]) <= MAX_PREVIEW_CHARS
    assert summary["truncated"] is True
    assert "preview-secret" not in summary["preview"]
    assert "basic-secret" not in summary["preview"]
    assert "client-preview-secret" not in summary["preview"]


def test_event_builder_bounds_summary_strings_without_flattening_structure():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    event = builder.build(
        "run.started",
        input_summary={
            "message_count": 1,
            "payload": "A" * 5000,
            "headers": ["Authorization: Bearer build-secret"],
        },
        output_summary={"payload": "B" * 5000},
        state_diff={"payload": "C" * 5000},
    )

    assert event["input_summary"]["message_count"] == 1
    assert len(event["input_summary"]["payload"]) <= MAX_PREVIEW_CHARS
    assert event["input_summary"]["payload"] == "A" * MAX_PREVIEW_CHARS
    assert event["input_summary"]["headers"][0] == "<redacted>"
    assert len(event["output_summary"]["payload"]) <= MAX_PREVIEW_CHARS
    assert len(event["state_diff"]["payload"]) <= MAX_PREVIEW_CHARS
