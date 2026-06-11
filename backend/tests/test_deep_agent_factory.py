from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from app.agent.deep import build_opendesign_deep_agent
from app.agent.deep.context import OpenDesignRunContext, context_from_submit
from app.agent.deep.modeling import resolve_model_name
from app.agent.deep.state import OpenDesignDeepAgentState
from app.agent.deep.subagents import build_subagents


def test_context_from_submit_uses_runtime_context_before_state() -> None:
    settings = SimpleNamespace(default_model="mock:assistant")
    context = context_from_submit(
        {
            "user_id": "user-a",
            "project_id": "project-a",
            "model": "openai:gpt-5.4-mini",
            "enabled_mcp_servers": ["rfem"],
            "enabled_tool_groups": ["rfem.read"],
        },
        {"model_selection": {"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"}},
        settings,
    )

    assert context == OpenDesignRunContext(
        user_id="user-a",
        project_id="project-a",
        model="openai:gpt-5.4-mini",
        enabled_mcp_servers=("rfem",),
        enabled_tool_groups=("rfem.read",),
        attachment_refs=(),
    )


def test_context_from_submit_falls_back_to_state_model_selection() -> None:
    settings = SimpleNamespace(default_model="mock:assistant")
    context = context_from_submit(
        {},
        {"model_selection": {"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"}},
        settings,
    )

    assert context.model == "deepseek:deepseek-v4-pro"


def test_resolve_model_name_rejects_empty_values() -> None:
    settings = SimpleNamespace(default_model="mock:assistant")
    assert resolve_model_name("", settings) == "mock:assistant"
    assert resolve_model_name(None, settings) == "mock:assistant"
    assert resolve_model_name(" openai:gpt-5.4-mini ", settings) == "openai:gpt-5.4-mini"


def test_deep_agent_state_extends_deep_agent_state() -> None:
    assert "__annotations__" in OpenDesignDeepAgentState.__dict__
    assert "pending_attachments" in OpenDesignDeepAgentState.__annotations__
    assert "mcp_snapshot" in OpenDesignDeepAgentState.__annotations__


def test_build_subagents_contains_required_open_design_agents() -> None:
    subagents = build_subagents(
        knowledge_tools=[],
        rfem_tools=[],
        attachment_tools=[],
    )
    names = {subagent["name"] for subagent in subagents}

    assert names == {
        "knowledge-researcher",
        "rfem-docs-researcher",
        "rfem-engineer",
        "attachment-analyst",
    }


def test_build_opendesign_deep_agent_returns_compiled_graph(tmp_path) -> None:
    settings = SimpleNamespace(
        default_model="mock:assistant",
        attachment_db_path=tmp_path / "attachments.sqlite",
        attachment_storage_root=tmp_path / "attachments",
        skills_dir=tmp_path / "skills",
    )
    agent = build_opendesign_deep_agent(
        settings=settings,
        checkpointer=None,
        store=None,
        thread_id="thread-a",
        base_tools=[],
    )

    assert hasattr(agent, "invoke")
    assert hasattr(agent, "ainvoke")


def test_required_deep_agent_skills_exist() -> None:
    skills_dir = Path("backend/skills")
    required = {
        "rfem-modeling",
        "rfem-approval-safety",
        "knowledge-citation",
        "attachment-analysis",
        "engineering-reporting",
    }
    actual = {path.parent.name for path in skills_dir.glob("*/SKILL.md")}

    assert required.issubset(actual)
