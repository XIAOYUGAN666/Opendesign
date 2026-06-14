from deepagents import DeepAgentState

from app.agent.coordinator.state import OpenDesignCoordinatorState


def test_coordinator_state_extends_deep_agent_state_without_redefining_todos() -> None:
    assert OpenDesignCoordinatorState.__orig_bases__ == (DeepAgentState,)

    annotations = OpenDesignCoordinatorState.__annotations__
    assert "pending_attachments" in annotations
    assert "attachment_refs" in annotations
    assert "mcp_snapshot" in annotations
    assert "selected_model" in annotations
    assert "model_trace" in annotations
    assert "todos" not in annotations
