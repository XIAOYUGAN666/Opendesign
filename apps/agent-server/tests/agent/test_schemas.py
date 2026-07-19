import pytest
from pydantic import ValidationError

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.runtime_context import coerce_runtime_context


def test_runtime_context_has_exact_minimal_fields() -> None:
    context = AgentRuntimeContext()

    assert set(AgentRuntimeContext.model_fields) == {
        "model",
        "reasoning_effort",
        "web_search_enabled",
        "user_time_zone",
        "approval_mode",
    }
    assert context.model is None
    assert context.reasoning_effort is None
    assert context.web_search_enabled is False
    assert context.user_time_zone is None
    assert context.approval_mode is None


def test_runtime_context_accepts_valid_iana_user_time_zones() -> None:
    for time_zone in ("Asia/Shanghai", "Europe/Berlin", "America/New_York"):
        assert AgentRuntimeContext(user_time_zone=time_zone).user_time_zone == time_zone


def test_runtime_context_rejects_invalid_or_non_strict_values() -> None:
    invalid_values = (
        {"web_search_enabled": "true"},
        {"web_search_enabled": 1},
        {"user_time_zone": 1},
        {"user_time_zone": "not/a-real-time-zone"},
        {"approval_mode": "AUTO"},
        {"approval_mode": "automatic"},
        {"current_date": "2026-07-17"},
        {"timezone": "Asia/Shanghai"},
        {"locale": "zh-CN"},
        {"feature_flags": ["web_search"]},
    )

    for value in invalid_values:
        with pytest.raises(ValidationError):
            AgentRuntimeContext.model_validate(value)


def test_runtime_context_rejects_frontend_tool_decisions() -> None:
    try:
        AgentRuntimeContext(skills=["rfem"], tools=["delete_object"])  # type: ignore[call-arg]
    except ValidationError as exc:
        assert "extra_forbidden" in str(exc)
    else:
        raise AssertionError("runtime context accepted forbidden frontend decisions")


def test_coerce_runtime_context_returns_only_validated_context() -> None:
    existing = AgentRuntimeContext(user_time_zone="Asia/Shanghai")

    assert coerce_runtime_context(None) == AgentRuntimeContext()
    assert coerce_runtime_context(existing) is existing
    assert coerce_runtime_context({"web_search_enabled": True}) == AgentRuntimeContext(
        web_search_enabled=True,
    )

    for value in ([], "not-a-context", 0, False):
        with pytest.raises(ValidationError):
            coerce_runtime_context(value)


def test_legacy_agent_schema_names_are_not_exported() -> None:
    import app.agent.params.response_format as schemas

    assert not hasattr(schemas, "Main" + "lineRuntimeContext")
    assert not hasattr(schemas, "Main" + "lineArtifact")
    assert not hasattr(schemas, "AgentArtifact")
