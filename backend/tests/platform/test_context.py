from app.platform.context import RequestContext


def test_request_context_builds_agent_server_metadata() -> None:
    context = RequestContext(
        user_id="user-1",
        organization_id="org-1",
        workspace_id="workspace-1",
        permissions=frozenset({"agents:run", "projects:read"}),
    )

    assert context.agent_server_metadata(project_id="project-1") == {
        "owner_id": "user-1",
        "organization_id": "org-1",
        "workspace_id": "workspace-1",
        "project_id": "project-1",
    }
