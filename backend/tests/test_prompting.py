from __future__ import annotations

from langchain_core.messages import SystemMessage

from app.agent.prompting import (
    PromptAssemblyContext,
    assemble_system_prompt,
    build_prompt_cache_key,
)


def _content(messages: list[SystemMessage]) -> str:
    return "\n\n".join(str(message.content) for message in messages)


def test_assemble_system_prompt_loads_stable_base_sections_in_order() -> None:
    result = assemble_system_prompt(
        PromptAssemblyContext(
            state={},
            memory_context="",
            skill_catalog="",
            enabled_tool_names=(),
        )
    )

    assert result.section_names[:4] == (
        "identity",
        "workflow",
        "tool_policy",
        "domain_policy",
    )
    content = _content(result.messages)
    assert "OpenDesign 工程助手" in content
    assert "Deep Agents" in content
    assert "TodoList" in content
    assert "subagents" in content
    assert "DEFAULT_MODEL" in content


def test_assemble_system_prompt_adds_dynamic_sections_only_when_state_requires() -> None:
    empty = assemble_system_prompt(
        PromptAssemblyContext(
            state={},
            memory_context="",
            skill_catalog="",
            enabled_tool_names=(),
        )
    )

    dynamic = assemble_system_prompt(
        PromptAssemblyContext(
            state={
                "web_search_enabled": True,
                "todo_rounds_since_update": 3,
                "context_summary": "[Compacted]\nOriginal goal",
                "background_notifications": ["legacy background"],
                "team_notifications": ["legacy team"],
                "team_protocols": [{"request_id": "legacy"}],
            },
            memory_context="- [user] user-preference-tabs: tabs",
            skill_catalog="- code-review: Review code carefully.",
            enabled_tool_names=(),
        )
    )

    assert "skill_catalog" not in empty.section_names
    assert "web_search" not in empty.section_names
    assert "todo_reminder" not in empty.section_names
    assert "context_summary" not in empty.section_names
    assert "memory" not in empty.section_names
    assert dynamic.section_names[-5:] == (
        "skill_catalog",
        "web_search",
        "todo_reminder",
        "context_summary",
        "memory",
    )
    content = _content(dynamic.messages)
    assert "可用技能目录" in content
    assert "联网搜索已开启" in content
    assert "Original goal" in content
    assert "user-preference-tabs" in content
    assert "legacy background" not in content
    assert "legacy team" not in content


def test_tools_section_reflects_actual_enabled_tools() -> None:
    result = assemble_system_prompt(
        PromptAssemblyContext(
            state={},
            memory_context="",
            skill_catalog="",
            enabled_tool_names=("write_todos", "mcp__rfem__create_nodes"),
        )
    )

    content = _content(result.messages)
    assert "当前可用工具" in content
    assert "write_todos" in content
    assert "mcp__rfem__create_nodes" in content
    assert "mcp__design__create_member" not in content


def test_workflow_prompt_describes_deep_agents_todos_subagents_and_hitl() -> None:
    result = assemble_system_prompt(
        PromptAssemblyContext(
            state={},
            memory_context="",
            skill_catalog="",
            enabled_tool_names=(),
        )
    )

    content = _content(result.messages)
    assert "Deep Agents 内建 TodoList" in content
    assert "stream.values.todos" in content
    assert "官方 Deep Agents subagents" in content
    assert "HITL interrupt/resume" in content
    assert "持久任务系统" not in content
    assert "task_create" not in content


def test_prompt_cache_key_is_stable_and_changes_when_context_changes() -> None:
    first = PromptAssemblyContext(
        state={"web_search_enabled": True, "todo_rounds_since_update": 0},
        memory_context="memory",
        skill_catalog="skills",
        enabled_tool_names=("write_todos", "mcp__rfem__create_nodes"),
    )
    same = PromptAssemblyContext(
        state={"todo_rounds_since_update": 0, "web_search_enabled": True},
        memory_context="memory",
        skill_catalog="skills",
        enabled_tool_names=("write_todos", "mcp__rfem__create_nodes"),
    )
    changed = PromptAssemblyContext(
        state={"web_search_enabled": False, "todo_rounds_since_update": 0},
        memory_context="memory",
        skill_catalog="skills",
        enabled_tool_names=("write_todos", "mcp__rfem__create_nodes"),
    )

    assert build_prompt_cache_key(first) == build_prompt_cache_key(same)
    assert build_prompt_cache_key(first) != build_prompt_cache_key(changed)
    assert assemble_system_prompt(first).cache_key == build_prompt_cache_key(first)
