from pathlib import Path

import pytest
from pydantic import ValidationError

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.runtime import coerce_runtime_context


def test_runtime_context_has_exact_minimal_fields() -> None:
    context = AgentRuntimeContext()

    assert set(AgentRuntimeContext.model_fields) == {
        "model",
        "reasoning_effort",
        "web_access_enabled",
        "user_time_zone",
    }
    assert context.model is None
    assert context.reasoning_effort is None
    assert context.web_access_enabled is False
    assert context.user_time_zone is None


def test_runtime_context_accepts_valid_iana_user_time_zones() -> None:
    for time_zone in ("Asia/Shanghai", "Europe/Berlin", "America/New_York"):
        assert AgentRuntimeContext(user_time_zone=time_zone).user_time_zone == time_zone


def test_runtime_context_rejects_invalid_or_non_strict_values() -> None:
    invalid_values = (
        {"web_access_enabled": "true"},
        {"web_access_enabled": 1},
        {"user_time_zone": 1},
        {"user_time_zone": "not/a-real-time-zone"},
        {"permission_profile": "auto_review"},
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
    assert coerce_runtime_context({"web_access_enabled": True}) == AgentRuntimeContext(
        web_access_enabled=True,
    )

    for value in ([], "not-a-context", 0, False):
        with pytest.raises(ValidationError):
            coerce_runtime_context(value)


def test_legacy_agent_schema_names_are_not_exported() -> None:
    response_format_dir = (
        Path(__file__).resolve().parents[2] / "app" / "agent" / "params" / "response_format"
    )
    assert not response_format_dir.exists()


def test_web_access_is_strict_and_old_field_is_rejected() -> None:
    assert AgentRuntimeContext().web_access_enabled is False
    assert AgentRuntimeContext(web_access_enabled=True).web_access_enabled is True
    for value in ({"web_search_enabled": True}, {"web_access_enabled": "true"}, {"web_access_enabled": 1}):
        with pytest.raises(ValidationError):
            AgentRuntimeContext.model_validate(value)


def test_web_tool_export_uses_authoritative_schemas_without_credentials() -> None:
    import json
    import subprocess
    import sys
    from app.agent.params.tools.schemas import WebReadArtifactV1

    root = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [sys.executable, str(root / "scripts/export_web_tool_contract.py")],
        cwd=root, capture_output=True, text=True, check=True,
    )
    exported = json.loads(result.stdout)
    assert exported == {
        "runtimeContext": AgentRuntimeContext.model_json_schema(),
        "artifact": WebReadArtifactV1.model_json_schema(),
    }
    assert set(exported["runtimeContext"]["properties"]) == {
        "model", "reasoning_effort", "user_time_zone", "web_access_enabled",
    }
    for forbidden in ("api_key", "apiKey", "credential", "token", "secret"):
        assert forbidden not in result.stdout
