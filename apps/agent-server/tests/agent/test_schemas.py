from pydantic import ValidationError

from app.agent.params.context_schema import AgentRuntimeContext


def test_runtime_context_allows_partial_non_model_context() -> None:
    context = AgentRuntimeContext()
    assert context.model is None
    assert context.reasoning_effort is None
    assert context.locale == "zh-CN"


def test_runtime_context_rejects_frontend_tool_decisions() -> None:
    try:
        AgentRuntimeContext(skills=["rfem"], tools=["delete_object"])  # type: ignore[call-arg]
    except ValidationError as exc:
        assert "extra_forbidden" in str(exc)
    else:
        raise AssertionError("runtime context accepted forbidden frontend decisions")


def test_legacy_agent_schema_names_are_not_exported() -> None:
    import app.agent.params.response_format as schemas

    assert not hasattr(schemas, "Main" + "lineRuntimeContext")
    assert not hasattr(schemas, "Main" + "lineArtifact")
    assert not hasattr(schemas, "AgentArtifact")
