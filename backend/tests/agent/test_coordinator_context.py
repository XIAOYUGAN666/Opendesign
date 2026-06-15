from types import SimpleNamespace

from app.agent.coordinator.context import OpenDesignRunContext, context_from_submit


def test_context_from_submit_prefers_runtime_context_values() -> None:
    context = context_from_submit(
        {
            "user_id": "user-a",
            "organization_id": "org-a",
            "workspace_id": "workspace-a",
            "project_id": "project-a",
            "permissions": ["agents:run", "agents:run", "knowledge:read"],
            "model": "openai:gpt-5.4-mini",
            "web_search_enabled": "true",
            "dlubal_knowledge_enabled": "1",
            "enabled_mcp_servers": ["rfem", "rfem", ""],
            "enabled_tool_groups": ["read_only", "model_editing"],
        },
        {
            "model_selection": {
                "mode": "manual",
                "model_id": "deepseek:deepseek-v4-pro",
            }
        },
        SimpleNamespace(default_model="openai:gpt-5.4-mini"),
    )

    assert context == OpenDesignRunContext(
        user_id="user-a",
        organization_id="org-a",
        workspace_id="workspace-a",
        project_id="project-a",
        permissions=frozenset({"agents:run", "knowledge:read"}),
        model="openai:gpt-5.4-mini",
        web_search_enabled=True,
        dlubal_knowledge_enabled=True,
        enabled_mcp_servers=("rfem",),
        enabled_tool_groups=("read_only", "model_editing"),
    )
    assert context.agent_server_metadata() == {
        "owner_id": "user-a",
        "organization_id": "org-a",
        "workspace_id": "workspace-a",
        "project_id": "project-a",
    }


def test_context_from_submit_ignores_legacy_state_model_selection() -> None:
    context = context_from_submit(
        {},
        {
            "model_selection": {
                "mode": "manual",
                "model_id": "deepseek:deepseek-v4-pro",
            }
        },
        SimpleNamespace(default_model="openai:gpt-5.4-mini"),
    )

    assert context == OpenDesignRunContext(
        user_id="local-user",
        project_id="local-project",
        model="openai:gpt-5.4-mini",
        web_search_enabled=False,
        dlubal_knowledge_enabled=False,
        enabled_mcp_servers=(),
        enabled_tool_groups=(),
    )
