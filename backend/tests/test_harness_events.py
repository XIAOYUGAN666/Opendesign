from __future__ import annotations

from pathlib import Path

from app.agent.harness.events import (
    HARNESS_EVENT_SCHEMA_VERSION,
    MAX_PREVIEW_CHARS,
    MAX_STRING_CHARS,
    HarnessEventBuilder,
    _bounded_sanitize,
    redact_mapping,
    summarize_value,
)


def _contains_truncation_marker(value):
    if isinstance(value, str) and (
        "<truncated>" in value or "... [truncated]" in value
    ):
        return True
    if isinstance(value, dict):
        if value.get("_truncated") is True:
            return True
        return any(_contains_truncation_marker(item) for item in value.values())
    if isinstance(value, (list, tuple, set)):
        return any(_contains_truncation_marker(item) for item in value)
    return False


def _wide_tree():
    return {
        f"k{index}": {
            f"j{nested_index}": list(range(50))
            for nested_index in range(50)
        }
        for index in range(50)
    }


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
    assert first["node_name"] == "agent"
    assert first["status"] == "started"
    assert first["sequence"] == 1
    assert first["metadata"]["kernel_mode"] == "shadow"
    assert second["sequence"] == 2
    assert second["parent_event_id"] == first["event_id"]


def test_event_builder_sanitizes_top_level_envelope_secret_text():
    builder = HarnessEventBuilder(
        thread_id="thread token=thread-secret",
        run_id="Authorization: Bearer run-secret",
        graph_id="graph client_secret=graph-secret",
        kernel_mode="shadow",
    )

    event = builder.build(
        "run.started token=event-secret",
        node_name="node Bearer node-secret",
        middleware="middleware service_api_key=middleware-secret",
        status="status x-api-key: status-secret",
    )

    rendered = repr(event)
    assert event["event_type"] == "run.started token=<redacted>"
    assert event["thread_id"] == "thread token=<redacted>"
    assert event["run_id"] == "<redacted>"
    assert event["graph_id"] == "graph client_secret=<redacted>"
    assert event["node_name"] == "node <redacted>"
    assert event["middleware"] == "middleware service_api_key=<redacted>"
    assert event["status"] == "status x-api-key: <redacted>"
    assert "event-secret" not in rendered
    assert "thread-secret" not in rendered
    assert "run-secret" not in rendered
    assert "graph-secret" not in rendered
    assert "node-secret" not in rendered
    assert "middleware-secret" not in rendered
    assert "status-secret" not in rendered


def test_event_builder_bounds_top_level_envelope_strings():
    long_value = "safe-" + ("A" * 1000)
    builder = HarnessEventBuilder(
        thread_id=long_value,
        run_id=long_value,
        graph_id=long_value,
        kernel_mode="shadow",
    )

    event = builder.build(
        long_value,
        node_name=long_value,
        middleware=long_value,
        status=long_value,
    )

    for field in (
        "event_type",
        "thread_id",
        "run_id",
        "graph_id",
        "node_name",
        "middleware",
        "status",
    ):
        assert len(event[field]) <= MAX_STRING_CHARS
        assert "<truncated>" in event[field]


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


def test_event_builder_preserves_kernel_mode_when_metadata_is_truncated():
    metadata = {f"caller_{index}": index for index in range(100)}
    metadata["kernel_mode"] = "caller-mode"
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    event = builder.build("run.started", metadata=metadata)

    assert event["metadata"]["kernel_mode"] == "shadow"
    assert event["metadata"]["_truncated"] is True
    assert "caller-mode" not in repr(event["metadata"])


def test_event_builder_bounds_kernel_mode_from_builder_metadata():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="x" * 1000,
    )

    event = builder.build("run.started")

    kernel_mode = event["metadata"]["kernel_mode"]
    assert len(kernel_mode) <= MAX_STRING_CHARS
    assert "<truncated>" in kernel_mode


def test_event_builder_redacts_secret_text_from_builder_kernel_mode():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="token=kernel-secret",
    )

    event = builder.build("run.started")

    rendered = repr(event)
    assert "kernel-secret" not in rendered
    assert "<redacted>" in rendered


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


def test_redact_mapping_preserves_token_metric_fields_and_redacts_token():
    redacted = redact_mapping(
        {
            "token_estimate": 123,
            "token_count": 9,
            "token_usage": {"total": 10},
            "token": "secret",
        }
    )

    assert redacted["token_estimate"] == 123
    assert redacted["token_count"] == 9
    assert redacted["token_usage"] == {"total": 10}
    assert redacted["token"] == "<redacted>"


def test_redact_mapping_redacts_explicit_secret_key_shapes():
    redacted = redact_mapping(
        {
            "my_access_token": "secret",
            "service_api_key": "secret",
            "client_secret": "secret",
        }
    )

    assert redacted["my_access_token"] == "<redacted>"
    assert redacted["service_api_key"] == "<redacted>"
    assert redacted["client_secret"] == "<redacted>"


def test_redact_mapping_catches_normalized_secret_keys_and_nested_values():
    redacted = redact_mapping(
        {
            "OPENAI_API_KEY": "sk-openai",
            "service_api_key": "sk-service",
            "client_secret": "client-secret",
            "access_token": "access-token",
            "refresh_token": "refresh-token",
            "internal_token": "internal-token",
            "github_token": "github-token",
            "serviceToken": "service-token",
            "x-api-key": "x-api-key-secret",
            "nested": [
                {"Authorization": "Bearer header-secret", "safe": "visible"},
                ("Authorization: Bearer tuple-secret", {"password": "pw"}),
                {"Basic set-secret", "visible"},
            ],
        }
    )

    assert redacted["OPENAI_API_KEY"] == "<redacted>"
    assert redacted["service_api_key"] == "<redacted>"
    assert redacted["client_secret"] == "<redacted>"
    assert redacted["access_token"] == "<redacted>"
    assert redacted["refresh_token"] == "<redacted>"
    assert redacted["internal_token"] == "<redacted>"
    assert redacted["github_token"] == "<redacted>"
    assert redacted["serviceToken"] == "<redacted>"
    assert redacted["x-api-key"] == "<redacted>"
    assert redacted["nested"][0]["Authorization"] == "<redacted>"
    assert redacted["nested"][0]["safe"] == "visible"
    assert redacted["nested"][1][0] == "<redacted>"
    assert redacted["nested"][1][1]["password"] == "<redacted>"
    assert "<redacted>" in redacted["nested"][2]
    assert "visible" in redacted["nested"][2]


def test_redact_mapping_preserves_token_like_non_secret_keys():
    redacted = redact_mapping(
        {
            "client_id": "client-123",
            "access_count": 7,
            "keyboard": "qwerty",
            "monkey": "visible",
        }
    )

    assert redacted["client_id"] == "client-123"
    assert redacted["access_count"] == 7
    assert redacted["keyboard"] == "qwerty"
    assert redacted["monkey"] == "visible"


def test_redact_mapping_redacts_prefixed_secret_key_shapes():
    redacted = redact_mapping(
        {
            "service_api_key": "service-secret",
            "vendor_client_secret": "vendor-secret",
            "my_access_token": "access-secret",
            "xapikey": "x-secret",
        }
    )

    assert redacted["service_api_key"] == "<redacted>"
    assert redacted["vendor_client_secret"] == "<redacted>"
    assert redacted["my_access_token"] == "<redacted>"
    assert redacted["xapikey"] == "<redacted>"


def test_test_fixtures_use_generic_secret_names():
    source = Path(__file__).read_text(encoding="utf-8").lower()

    assert "dlu" + "bal" not in source


def test_summarize_value_keeps_large_payloads_bounded():
    summary = summarize_value({"text": "A" * 5000})

    assert summary["type"] == "dict"
    assert summary["truncated"] is True
    assert summary["size"] < 1000
    assert "preview" in summary
    assert _contains_truncation_marker(summary["preview"])


def test_summarize_value_bounds_nested_wide_tree_with_global_budget():
    summary = summarize_value(_wide_tree())

    assert summary["size"] < 20000
    assert summary["truncated"] is True
    assert _contains_truncation_marker(summary["preview"])


def test_summarize_value_bounds_huge_mapping_keys_and_reports_truncation():
    class HugeKey:
        def __str__(self):
            return "large-key-" + ("A" * 5000)

    summary = summarize_value({HugeKey(): "visible"})

    assert summary["truncated"] is True
    assert summary["size"] < 1000
    assert "<truncated>" in summary["preview"]


def test_event_builder_bounds_huge_mapping_keys_in_event_payloads():
    class HugeKey:
        def __str__(self):
            return "event-key-" + ("A" * 5000)

    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    event = builder.build("run.started", input_summary={HugeKey(): "visible"})

    key = next(iter(event["input_summary"]))
    rendered = repr(event)
    assert len(key) <= MAX_STRING_CHARS
    assert "<truncated>" in key
    assert len(rendered) < 2000


def test_event_builder_bounds_nested_wide_tree_summary_with_global_budget():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    event = builder.build("run.started", input_summary=_wide_tree())

    assert len(repr(event["input_summary"])) < 20000
    assert _contains_truncation_marker(event["input_summary"])


def test_redact_mapping_bounds_large_mapping_entries_with_marker():
    redacted = redact_mapping({f"item_{index}": index for index in range(2000)})

    assert len(redacted) < 2000
    assert redacted["_truncated"] is True


def test_summarize_value_marks_deep_nesting_cutoff():
    value = {"level": {"level": {"level": {"level": {"level": {"level": "deep"}}}}}}

    summary = summarize_value(value)

    assert summary["truncated"] is True
    assert "_truncated" in summary["preview"]


def test_summarize_value_describes_unknown_objects_without_repr_payload():
    class Unknown:
        def __repr__(self):
            return "Unknown(secret-from-repr)"

    summary = summarize_value({"obj": Unknown()})

    assert "secret-from-repr" not in summary["preview"]
    assert "<Unknown>" in summary["preview"]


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


def test_summarize_value_redacts_large_secret_strings_with_bounded_preview():
    summary = summarize_value("token=large-secret " + ("A" * 10000))

    assert len(summary["preview"]) <= MAX_PREVIEW_CHARS
    assert summary["truncated"] is True
    assert "large-secret" not in summary["preview"]
    assert "<redacted>" in summary["preview"]


def test_summarize_value_redacts_key_value_secret_strings():
    summary = summarize_value("token=plain-secret")

    assert "plain-secret" not in summary["preview"]
    assert "<redacted>" in summary["preview"]


def test_summarize_value_redacts_prefixed_key_value_secret_strings():
    secret_strings = [
        ("openai_api_key=raw-secret", "raw-secret"),
        ("service-api-key: service-secret", "service-secret"),
        ("my_access_token=my-secret", "my-secret"),
        ("vendor_client_secret=vendor-secret", "vendor-secret"),
    ]

    for raw_value, secret in secret_strings:
        summary = summarize_value(raw_value)

        assert secret not in summary["preview"]
        assert "<redacted>" in summary["preview"]


def test_summarize_value_redacts_secret_assignment_after_plain_assignment():
    secret_strings = [
        (
            "client_id=abc serviceToken=secret-value",
            "client_id=abc",
            "secret-value",
        ),
        (
            "token_estimate=128 github_token=ghp_secretvalue",
            "token_estimate=128",
            "ghp_secretvalue",
        ),
    ]

    for raw_value, visible_assignment, secret in secret_strings:
        summary = summarize_value(raw_value)

        assert visible_assignment in summary["preview"]
        assert secret not in summary["preview"]
        assert "<redacted>" in summary["preview"]


def test_summarize_value_redacts_key_value_secret_bytes():
    summary = summarize_value(b"token=byte-secret")

    assert "byte-secret" not in summary["preview"]
    assert "<redacted>" in summary["preview"]


def test_summarize_value_does_not_preview_plain_bytes_content():
    summary = summarize_value(b"plain-bytes")

    assert "plain-bytes" not in summary["preview"]


def test_summarize_value_redacts_authorization_secret_bytes():
    summary = summarize_value(b"Authorization: Bearer byte-secret")

    assert "byte-secret" not in summary["preview"]
    assert "<redacted>" in summary["preview"]


def test_summarize_value_decodes_only_bounded_slice_for_large_bytes():
    class GuardedBytes(bytes):
        def decode(self, *args, **kwargs):
            raise AssertionError("full bytes decode should not be called")

    raw = GuardedBytes(b"token=byte-secret " + (b"A" * 10000))

    summary = summarize_value(raw)

    assert summary["type"] == "GuardedBytes"
    assert summary["truncated"] is True
    assert "byte-secret" not in summary["preview"]
    assert "<bytes len=10018" in summary["preview"]
    assert "<redacted>" in summary["preview"]
    assert "<truncated>" in summary["preview"]


def test_summarize_value_safely_summarizes_non_utf8_bytes():
    summary = summarize_value(b"\xff\xfe\xfd")

    assert "<bytes len=3>" in summary["preview"]


def test_summarize_value_redacts_json_like_secret_strings():
    summary = summarize_value('{"api_key":"json-secret"}')

    assert "json-secret" not in summary["preview"]
    assert "<redacted>" in summary["preview"]


def test_summarize_value_redacts_nested_raw_secret_strings():
    summary = summarize_value({"raw": "api_key=raw-secret"})

    assert "raw-secret" not in summary["preview"]
    assert "<redacted>" in summary["preview"]


def test_summarize_value_redacts_secret_text_from_mapping_keys():
    summary = summarize_value({"token=key-secret": "visible"})

    assert "key-secret" not in summary["preview"]
    assert "<redacted>" in summary["preview"]


def test_summarize_value_does_not_preview_plain_bytes_mapping_key():
    summary = summarize_value({b"plain-bytes": "visible"})

    assert "plain-bytes" not in summary["preview"]
    assert "<bytes len=11>" in summary["preview"]


def test_summarize_value_redacts_secret_bytes_mapping_key():
    summary = summarize_value({b"token=byte-key-secret": "visible"})

    assert "byte-key-secret" not in summary["preview"]
    assert "<redacted>" in summary["preview"]
    assert "<bytes len=21 <redacted>>" in summary["preview"]


def test_summarize_value_redacts_prefixed_secret_text_from_mapping_keys():
    summary = summarize_value({"service_api_key=key-secret": "visible"})

    assert "key-secret" not in summary["preview"]
    assert "<redacted>" in summary["preview"]


def test_summarize_value_preserves_non_secret_message_count_key():
    summary = summarize_value({"message_count": 1})

    assert "message_count" in summary["preview"]
    assert "<redacted>" not in summary["preview"]


def test_summarize_value_redacts_bare_tokens_from_mapping_keys():
    raw_token = "ghp_abcdefghijklmnopqrstuvwxyz123456"

    summary = summarize_value({raw_token: "visible", "message_count": 1})

    assert raw_token not in summary["preview"]
    assert "ghp_" not in summary["preview"]
    assert "message_count" in summary["preview"]


def test_event_builder_redacts_secret_text_from_mapping_keys():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    event = builder.build(
        "run.started",
        input_summary={"token=event-key-secret": "visible", "message_count": 1},
    )

    rendered = repr(event)
    assert "event-key-secret" not in rendered
    assert "<redacted>" in rendered
    assert "message_count" in rendered


def test_event_builder_does_not_emit_plain_bytes_mapping_key_content():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    event = builder.build(
        "run.started",
        input_summary={b"plain-bytes": "visible"},
    )

    key = next(iter(event["input_summary"]))
    rendered = repr(event)
    assert not isinstance(key, bytes)
    assert key == "<bytes len=11>"
    assert "plain-bytes" not in rendered


def test_event_builder_classifies_secret_bytes_mapping_keys_without_emitting_content():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    event = builder.build(
        "run.started",
        input_summary={
            b"api_key": "byte-api-secret",
            b"token": "byte-token-secret",
        },
    )

    rendered = repr(event)
    assert set(event["input_summary"]) == {"<bytes len=7>", "<bytes len=5>"}
    assert event["input_summary"]["<bytes len=7>"] == "<redacted>"
    assert event["input_summary"]["<bytes len=5>"] == "<redacted>"
    assert "byte-api-secret" not in rendered
    assert "byte-token-secret" not in rendered
    assert "api_key" not in rendered
    assert "b'token'" not in rendered


def test_event_builder_redacts_bare_tokens_from_mapping_keys():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )
    raw_token = "ghp_abcdefghijklmnopqrstuvwxyz123456"

    event = builder.build(
        "run.started",
        input_summary={raw_token: "visible", "message_count": 1},
    )

    rendered = repr(event)
    assert raw_token not in rendered
    assert "ghp_" not in rendered
    assert "message_count" in rendered


def test_summarize_value_redacts_common_bare_token_shapes():
    token_cases = [
        ("sk-live-abc1234567890abcdef", "sk-live"),
        ("ghp_abc1234567890abcdef", "ghp_"),
        ("xoxb-abc1234567890abcdef", "xoxb-"),
        ("AIzaSyabc1234567890abcdef", "AIza"),
    ]

    for raw_token, leaked_prefix in token_cases:
        summary = summarize_value(f"provider returned {raw_token}")

        assert raw_token not in summary["preview"]
        assert leaked_prefix not in summary["preview"]
        assert "<redacted>" in summary["preview"]


def test_event_builder_redacts_common_bare_tokens_from_payloads():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )
    raw_token = "ghp_abc1234567890abcdef"

    event = builder.build(
        "run.started",
        input_summary={"message": f"provider returned {raw_token}"},
    )

    rendered = repr(event)
    assert raw_token not in rendered
    assert "ghp_" not in rendered
    assert "<redacted>" in rendered


def test_event_builder_redacts_secret_bytes_from_payloads():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    event = builder.build(
        "run.started",
        input_summary={"blob": b"token=byte-secret"},
    )

    rendered = repr(event)
    assert not isinstance(event["input_summary"]["blob"], bytes)
    assert "byte-secret" not in rendered
    assert "b'token=byte-secret'" not in rendered
    assert "<redacted>" in rendered


def test_event_builder_does_not_emit_plain_bytes_content():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    event = builder.build(
        "run.started",
        input_summary={"blob": b"plain-bytes"},
    )

    blob = event["input_summary"]["blob"]
    assert not isinstance(blob, bytes)
    assert "plain-bytes" not in repr(blob)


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
    assert _contains_truncation_marker(event["input_summary"]["payload"])
    assert event["input_summary"]["headers"][0] == "<redacted>"
    assert len(event["output_summary"]["payload"]) <= MAX_PREVIEW_CHARS
    assert len(event["state_diff"]["payload"]) <= MAX_PREVIEW_CHARS
    assert _contains_truncation_marker(event["output_summary"]["payload"])
    assert _contains_truncation_marker(event["state_diff"]["payload"])


def test_event_builder_bounds_large_summary_sequences_with_marker():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    event = builder.build(
        "run.started",
        input_summary={"message_count": 1, "items": list(range(2000))},
    )

    assert event["input_summary"]["message_count"] == 1
    assert len(event["input_summary"]["items"]) < 2000
    assert _contains_truncation_marker(event["input_summary"]["items"])


def test_bounded_sanitize_marks_sequences_when_global_budget_exhausts():
    sequence_cases = [
        [0, 1, 2],
        (0, 1, 2),
        {0, 1, 2},
    ]

    for raw_value in sequence_cases:
        sanitized, truncated = _bounded_sanitize(
            raw_value,
            max_nodes=2,
            max_sequence_items=100,
        )

        assert truncated is True
        assert _contains_truncation_marker(sanitized)


def test_event_builder_bounds_error_recovery_and_metadata_and_redacts_strings():
    builder = HarnessEventBuilder(
        thread_id="thread-1",
        run_id="run-1",
        graph_id="agent",
        kernel_mode="shadow",
    )

    event = builder.build(
        "run.failed",
        status="error",
        error={
            "messages": ["token=error-secret", "A" * 5000],
            "details": list(range(2000)),
        },
        recovery={
            "steps": list(range(2000)),
            "raw": "client_secret=recovery-secret",
        },
        metadata={
            "kernel_mode": "bad",
            "raw": "x-api-key: metadata-secret",
            "large": list(range(2000)),
        },
    )

    rendered = repr(event)
    assert "error-secret" not in rendered
    assert "recovery-secret" not in rendered
    assert "metadata-secret" not in rendered
    assert len(event["error"]["details"]) < 2000
    assert len(event["recovery"]["steps"]) < 2000
    assert len(event["metadata"]["large"]) < 2000
    assert len(event["error"]["messages"][1]) <= MAX_PREVIEW_CHARS
    assert _contains_truncation_marker(event["error"])
    assert _contains_truncation_marker(event["recovery"])
    assert _contains_truncation_marker(event["metadata"])
    assert event["metadata"]["kernel_mode"] == "shadow"


def test_summarize_value_redacts_camel_case_secret_text_keys():
    assignment_summary = summarize_value("serviceToken=camel-secret")
    json_summary = summarize_value('{"serviceToken":"json-camel-secret"}')

    assert "camel-secret" not in assignment_summary["preview"]
    assert "json-camel-secret" not in json_summary["preview"]
    assert "<redacted>" in assignment_summary["preview"]
    assert "<redacted>" in json_summary["preview"]


def test_summarize_value_preserves_token_metric_text_keys():
    summary = summarize_value(
        "token_estimate=128 token_count=9 token_usage=321"
    )

    assert "token_estimate=128" in summary["preview"]
    assert "token_count=9" in summary["preview"]
    assert "token_usage=321" in summary["preview"]
    assert "<redacted>" not in summary["preview"]
