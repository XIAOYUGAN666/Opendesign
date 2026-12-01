from types import SimpleNamespace

import pytest

from src.agent.runtime.run_config import require_graph_schema_version
from src.agent.subagents.collaboration import tools
from src.agent.subagents.collaboration.model import select_child_model
from src.interfaces.langgraph.routes import subagents


def test_previous_thread_schema_cannot_write_after_cutover():
    with pytest.raises(ValueError, match="GRAPH_SCHEMA_VERSION_UNSUPPORTED"):
        require_graph_schema_version({"graph_schema_version": "agent-chat-20261028"})


def test_general_task_controls_are_absent_and_knowledge_tools_have_fixed_scope():
    assert not hasattr(tools, "create_plugin_task_tools")
    assert not any(route.path.endswith("/control") for route in subagents.routes)
    available = tools.create_knowledge_task_tools(SimpleNamespace())
    assert {action.name for action in available} == {
        "start_knowledge_task", "check_knowledge_task", "wait_knowledge_task",
        "cancel_knowledge_task",
    }
    start = next(action for action in available if action.name == "start_knowledge_task")
    assert set(start.tool_call_schema.model_json_schema()["properties"]) == {"task_name", "description"}


def test_fixed_role_model_uses_its_own_default_effort_and_keeps_fixed_effort():
    parent = SimpleNamespace(model="deepseek:deepseek-v4-pro", reasoning_effort="max")
    role_model = "openai:gpt-6-luna"
    assert select_child_model(role_model, None, None, None, parent).reasoning_effort == "medium"
    fixed = select_child_model(role_model, "high", parent.model, "low", parent)
    assert (fixed.model, fixed.reasoning_effort) == (role_model, "high")
