from types import SimpleNamespace
from uuid import uuid4

from starlette.testclient import TestClient

from src.agent.workspace.api_client import WorkspaceRuntimeBindingError
from src.interfaces.langgraph.routes import workspace_runtime
from src.interfaces.langgraph.app import app


def test_readiness_checks_the_exact_current_binding(monkeypatch):
    workspace_id = uuid4()
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "test-ui-token")
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:2024")
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "test-runtime-token")

    async def binding(expected_workspace, expected_version):
        assert expected_workspace == workspace_id
        if expected_version != 3:
            raise WorkspaceRuntimeBindingError("WORKSPACE_BINDING_CHANGED")
        return SimpleNamespace(workspace_id=workspace_id, workspace_binding_version=3)

    monkeypatch.setattr(workspace_runtime, "get_runtime_binding", binding)
    client = TestClient(app)
    url = f"/workspace-runtime/workspaces/{workspace_id}/readiness"
    assert client.get(url, params={"bindingVersion": 3}).status_code == 403
    headers = {"Authorization": "Bearer test-ui-token"}
    response = client.get(url, params={"bindingVersion": 3}, headers=headers)
    assert response.json() == {
        "schemaVersion": 1, "workspaceId": str(workspace_id),
        "workspaceBindingVersion": 3, "ready": True, "reason": None,
    }
    stale = client.get(url, params={"bindingVersion": 2}, headers=headers)
    assert stale.json()["reason"] == "WORKSPACE_BINDING_CHANGED"
