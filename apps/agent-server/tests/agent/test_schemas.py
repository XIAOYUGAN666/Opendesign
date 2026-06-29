from pydantic import ValidationError

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.response_format import (
    AgentArtifact,
    Assumption,
)


def test_runtime_context_uses_server_default_model_when_missing() -> None:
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


def test_artifact_requires_auditable_assumptions() -> None:
    artifact = AgentArtifact(
        known_facts=["thread contains a user request"],
        missing_facts=["project file path"],
        assumptions=[
            Assumption(
                claim="Use engineering_default because no project file is visible.",
                source="engineering_default",
                why_used="The request can safely proceed as a planning artifact.",
                confidence="medium",
                risk="The plan may need adjustment after project files are connected.",
                needs_verification=True,
            )
        ],
        risks=["Context may be incomplete."],
        next_actions=["Connect workspace files before executing side-effect tools."],
    )
    assert artifact.assumptions[0].source == "engineering_default"


def test_legacy_agent_schema_names_are_not_exported() -> None:
    import app.agent.params.response_format as schemas

    assert not hasattr(schemas, "Main" + "lineRuntimeContext")
    assert not hasattr(schemas, "Main" + "lineArtifact")
