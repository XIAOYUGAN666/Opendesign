from __future__ import annotations

import app.agent.harness as harness
from app.agent.harness import HarnessError, HarnessErrorCategory
from app.agent.harness.errors import (
    RecoveryAction,
    classify_exception,
    default_recovery_action,
)


def test_model_timeout_defaults_to_safe_retry():
    error = classify_exception(
        TimeoutError("provider timeout"),
        source="model",
        operation="model.invoke",
    )

    assert error["category"] == "model"
    assert error["code"] == "TIMEOUT"
    assert error["retryable"] is True
    assert error["safe_to_repeat"] is True
    assert error["metadata"]["operation"] == "model.invoke"
    assert default_recovery_action(error) is RecoveryAction.RETRY


def test_tool_validation_error_continues_with_error_message_by_default():
    error = classify_exception(
        ValueError("missing required field: name"),
        source="tool",
        operation="tool.invoke",
    )

    assert error["category"] == "tool"
    assert error["code"] == "VALIDATION_ERROR"
    assert error["recoverable_by_model"] is True
    assert error["safe_to_repeat"] is False
    assert default_recovery_action(error) is not RecoveryAction.REPAIR_AND_RETRY
    assert default_recovery_action(error) is RecoveryAction.CONTINUE_WITH_ERROR_MESSAGE


def test_tool_validation_error_can_repair_and_retry_when_safe_to_repeat():
    error = classify_exception(
        ValueError("missing required field: name"),
        source="tool",
        operation="tool.invoke",
        safe_to_repeat=True,
    )

    assert error["category"] == "tool"
    assert error["code"] == "VALIDATION_ERROR"
    assert error["recoverable_by_model"] is True
    assert error["safe_to_repeat"] is True
    assert default_recovery_action(error) is RecoveryAction.REPAIR_AND_RETRY


def test_unknown_tool_runtime_aborts_without_retry():
    error = classify_exception(
        RuntimeError("external system exploded"),
        source="tool",
        operation="tool.invoke",
    )

    assert error["category"] == "tool"
    assert error["code"] == "UNKNOWN"
    assert error["retryable"] is False
    assert error["safe_to_repeat"] is False
    assert default_recovery_action(error) is RecoveryAction.ABORT_RUN


def test_rate_limit_is_retryable_transient_error():
    error = classify_exception(
        RuntimeError("HTTP 429 rate limit"),
        source="model",
        operation="model.invoke",
    )

    assert error["category"] == "model"
    assert error["code"] == "RATE_LIMIT"
    assert error["retryable"] is True
    assert error["safe_to_repeat"] is True
    assert default_recovery_action(error) is RecoveryAction.RETRY


def test_overloaded_and_http_5xx_are_provider_5xx_errors():
    overloaded = classify_exception(
        RuntimeError("provider overloaded 529"),
        source="model",
        operation="model.invoke",
    )
    server_error = classify_exception(
        RuntimeError("HTTP 503 service unavailable"),
        source="model",
        operation="model.invoke",
    )

    assert overloaded["code"] == "PROVIDER_5XX"
    assert server_error["code"] == "PROVIDER_5XX"
    assert overloaded["retryable"] is True
    assert server_error["retryable"] is True


def test_transport_errors_are_retryable_but_tools_are_not_safe_by_default():
    error = classify_exception(
        ConnectionError("transport connection reset"),
        source="tool",
        operation="tool.invoke",
    )

    assert error["category"] == "tool"
    assert error["code"] == "TRANSPORT"
    assert error["retryable"] is True
    assert error["safe_to_repeat"] is False
    assert default_recovery_action(error) is RecoveryAction.CONTINUE_WITH_ERROR_MESSAGE


def test_safe_to_repeat_can_be_explicitly_enabled_for_tools():
    error = classify_exception(
        TimeoutError("tool timeout"),
        source="tool",
        operation="tool.invoke",
        safe_to_repeat=True,
    )

    assert error["code"] == "TIMEOUT"
    assert error["retryable"] is True
    assert error["safe_to_repeat"] is True
    assert default_recovery_action(error) is RecoveryAction.RETRY


def test_auth_and_permission_errors_interrupt_for_user():
    error = classify_exception(
        PermissionError("auth token expired"),
        source="middleware",
        operation="middleware.before_model",
    )

    assert error["category"] == "middleware"
    assert error["code"] == "AUTH_REQUIRED"
    assert error["requires_user"] is True
    assert default_recovery_action(error) is RecoveryAction.INTERRUPT_FOR_USER


def test_schema_errors_are_repairable_by_model():
    error = classify_exception(
        TypeError("schema validation failed for response"),
        source="model",
        operation="model.parse",
    )

    assert error["category"] == "model"
    assert error["code"] == "VALIDATION_ERROR"
    assert error["recoverable_by_model"] is True
    assert default_recovery_action(error) is RecoveryAction.REPAIR_AND_RETRY


def test_runtime_validation_errors_are_repairable_by_model():
    error = classify_exception(
        ValueError("json decode validation failed"),
        source="parser",
        operation="parser.parse",
    )

    assert error["category"] == "runtime"
    assert error["code"] == "VALIDATION_ERROR"
    assert error["recoverable_by_model"] is True
    assert default_recovery_action(error) is RecoveryAction.REPAIR_AND_RETRY


def test_unknown_source_is_runtime_category():
    error = classify_exception(
        RuntimeError("unexpected failure"),
        source="unknown-subsystem",
        operation="graph.step",
    )

    assert error["category"] == "runtime"
    assert error["code"] == "UNKNOWN"
    assert default_recovery_action(error) is RecoveryAction.ABORT_RUN


def test_short_metadata_is_preserved_and_cannot_override_operation():
    error = classify_exception(
        RuntimeError("failed"),
        source="runtime",
        operation="graph.step",
        metadata={"attempt": 2, "operation": "caller.override", "trace_id": "abc123"},
    )

    assert error["metadata"] == {
        "operation": "graph.step",
        "attempt": 2,
        "trace_id": "abc123",
    }


def test_large_metadata_is_bounded_and_marked_truncated():
    metadata = {f"key_{index:03d}": index for index in range(100)}

    error = classify_exception(
        RuntimeError("failed"),
        source="runtime",
        operation="graph.step",
        metadata=metadata,
    )

    assert error["metadata"]["operation"] == "graph.step"
    assert error["metadata"]["_truncated"] is True
    assert len(error["metadata"]) <= 52
    assert len(error["metadata"]) < len(metadata)


def test_exception_messages_are_redacted_and_bounded():
    error = classify_exception(
        RuntimeError(
            "request failed Authorization: Bearer auth-secret "
            "api_key=api-secret token=token-secret "
            + "x" * 2000,
        ),
        source="runtime",
        operation="graph.step",
    )

    for field in ("message", "raw_message"):
        value = error[field]
        assert "auth-secret" not in value
        assert "api-secret" not in value
        assert "token-secret" not in value
        assert "Bearer auth-secret" not in value
        assert "<redacted>" in value
        assert len(value) <= 1000


def test_empty_exception_message_fallback_type_is_redacted_and_bounded():
    exception_type = type(
        "ProviderFailure api_key=api-secret token=token-secret " + "x" * 2000,
        (RuntimeError,),
        {},
    )

    error = classify_exception(
        exception_type(""),
        source="runtime",
        operation="graph.step",
    )

    for field in ("message", "raw_type"):
        value = error[field]
        assert "api-secret" not in value
        assert "token-secret" not in value
        assert "<redacted>" in value
        assert len(value) <= 1000


def test_oauth_http_503_is_provider_5xx_not_auth_required():
    error = classify_exception(
        RuntimeError("OAuth provider HTTP 503"),
        source="model",
        operation="model.invoke",
    )

    assert error["code"] == "PROVIDER_5XX"
    assert error["requires_user"] is False


def test_http_401_and_permission_error_remain_auth_required():
    http_error = classify_exception(
        RuntimeError("HTTP 401 unauthorized"),
        source="model",
        operation="model.invoke",
    )
    permission_error = classify_exception(
        PermissionError("OAuth credential expired"),
        source="middleware",
        operation="middleware.before_model",
    )

    assert http_error["code"] == "AUTH_REQUIRED"
    assert http_error["requires_user"] is True
    assert permission_error["code"] == "AUTH_REQUIRED"
    assert permission_error["requires_user"] is True


def test_metadata_secret_values_and_keys_are_redacted_and_bounded():
    metadata = {
        "api_key": "api-secret",
        "Authorization": "Bearer auth-secret",
        "note": "token=token-secret " + "x" * 1000,
        **{f"key_{index:03d}": index for index in range(100)},
    }

    error = classify_exception(
        RuntimeError("failed"),
        source="runtime",
        operation="graph.step",
        metadata=metadata,
    )

    serialized_metadata = repr(error["metadata"])
    assert error["metadata"]["operation"] == "graph.step"
    assert error["metadata"]["_truncated"] is True
    assert len(error["metadata"]) <= 52
    assert "api_key" not in serialized_metadata
    assert "Authorization" not in serialized_metadata
    assert "api-secret" not in serialized_metadata
    assert "auth-secret" not in serialized_metadata
    assert "token-secret" not in serialized_metadata
    assert "<redacted>" in serialized_metadata
    assert len(error["metadata"]["note"]) <= 500


def test_harness_package_exports_error_api():
    assert harness.HarnessError is HarnessError
    assert harness.HarnessErrorCategory is HarnessErrorCategory
    assert harness.RecoveryAction is RecoveryAction
    assert harness.classify_exception is classify_exception
    assert harness.default_recovery_action is default_recovery_action
