from types import SimpleNamespace

from app.agent.coordinator.context import OpenDesignRunContext, context_from_submit


def test_context_from_submit_prefers_runtime_context_values() -> None:
    context = context_from_submit(
        {
            "user_id": "user-a",
            "project_id": "project-a",
            "model": "openai:gpt-5.4-mini",
            "web_search_enabled": "true",
            "dlubal_knowledge_enabled": "1",
            "enabled_mcp_servers": ["rfem", "rfem", ""],
            "enabled_tool_groups": ["read_only", "model_editing"],
            "attachment_refs": ["att-1", ""],
        },
        {
            "model_selection": {
                "mode": "manual",
                "model_id": "deepseek:deepseek-v4-pro",
            }
        },
        SimpleNamespace(default_model="mock:assistant"),
    )

    assert context == OpenDesignRunContext(
        user_id="user-a",
        project_id="project-a",
        model="openai:gpt-5.4-mini",
        web_search_enabled=True,
        dlubal_knowledge_enabled=True,
        enabled_mcp_servers=("rfem",),
        enabled_tool_groups=("read_only", "model_editing"),
        attachment_refs=("att-1",),
    )


def test_context_from_submit_falls_back_to_state_and_local_defaults() -> None:
    context = context_from_submit(
        {},
        {
            "model_selection": {
                "mode": "manual",
                "model_id": "deepseek:deepseek-v4-pro",
            }
        },
        SimpleNamespace(default_model="mock:assistant"),
    )

    assert context == OpenDesignRunContext(
        user_id="local-user",
        project_id="local-project",
        model="deepseek:deepseek-v4-pro",
        web_search_enabled=False,
        dlubal_knowledge_enabled=False,
        enabled_mcp_servers=(),
        enabled_tool_groups=(),
        attachment_refs=(),
    )
