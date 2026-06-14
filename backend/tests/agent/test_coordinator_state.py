from deepagents import DeepAgentState
from typing_extensions import get_original_bases

from app.agent.coordinator.state import OpenDesignCoordinatorState


def test_coordinator_state_extends_deep_agent_state_without_redefining_todos() -> None:
    assert DeepAgentState in get_original_bases(OpenDesignCoordinatorState)

    coordinator_fields = (
        OpenDesignCoordinatorState.__annotations__.keys()
        - DeepAgentState.__annotations__.keys()
    )
    assert {
        "pending_attachments",
        "attachment_refs",
        "mcp_snapshot",
        "selected_model",
        "model_trace",
    }.issubset(coordinator_fields)
    assert "todos" not in coordinator_fields
