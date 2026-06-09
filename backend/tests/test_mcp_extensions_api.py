from __future__ import annotations

from fastapi.testclient import TestClient

from app.api.app import app
from app.mcp_extensions.service import McpExtensionService


def test_mcp_extensions_api_lists_connectors_and_capability_counts():
    client = TestClient(app)

    response = client.get("/api/mcp/extensions/connectors")

    assert response.status_code == 200
    assert isinstance(response.json()["catalog_revision"], str)
    assert response.json()["catalog_revision"]
    mock = next(item for item in response.json()["items"] if item["connector_id"] == "mock")
    assert mock["display_name"] == "Mock MCP"
    assert mock["capability_counts"] == {"tools": 3, "resources": 1, "prompts": 1}
    assert mock["custom_server_supported"] is False


def test_mcp_extensions_api_returns_tools_resources_and_prompts():
    client = TestClient(app)

    response = client.get("/api/mcp/extensions/connectors/mock/capabilities")

    assert response.status_code == 200
    body = response.json()
    tool_names = {tool["canonical_name"] for tool in body["tools"]}
    assert "mcp__mock__search_catalog" in tool_names
    assert "mcp__mock__create_design_item" in tool_names
    assert body["resources"][0]["name"] == "mock://catalog"
    assert body["prompts"][0]["name"] == "mock_design_brief"


def test_mcp_extensions_thread_settings_round_trip():
    client = TestClient(app)

    response = client.put(
        "/api/mcp/extensions/threads/thread-api-1",
        json={
            "enabled_connectors": ["mock"],
            "enabled_tools": {"mock": ["mcp__mock__search_catalog"]},
            "disabled_tools": {"mock": ["mcp__mock__create_design_item"]},
        },
    )
    loaded = client.get("/api/mcp/extensions/threads/thread-api-1")

    assert response.status_code == 200
    assert loaded.status_code == 200
    assert loaded.json()["enabled_connectors"] == ["mock"]
    assert loaded.json()["enabled_tools"] == {"mock": ["mcp__mock__search_catalog"]}
    assert loaded.json()["disabled_tools"] == {"mock": ["mcp__mock__create_design_item"]}
    assert isinstance(loaded.json()["catalog_revision"], str)


def test_mcp_extensions_thread_settings_reject_unknown_connector():
    client = TestClient(app)

    response = client.put(
        "/api/mcp/extensions/threads/thread-api-invalid-connector",
        json={
            "enabled_connectors": ["custom_server"],
            "enabled_tools": {},
            "disabled_tools": {},
        },
    )

    assert response.status_code == 400
    assert "Unknown connector" in response.json()["detail"]


def test_mcp_extensions_thread_settings_reject_unknown_tool():
    client = TestClient(app)

    response = client.put(
        "/api/mcp/extensions/threads/thread-api-invalid-tool",
        json={
            "enabled_connectors": ["mock"],
            "enabled_tools": {"mock": ["mcp__mock__not_real"]},
            "disabled_tools": {},
        },
    )

    assert response.status_code == 400
    assert "Unknown tool" in response.json()["detail"]


def test_mcp_extensions_thread_settings_reject_disabled_unknown_tool():
    client = TestClient(app)

    response = client.put(
        "/api/mcp/extensions/threads/thread-api-invalid-disabled-tool",
        json={
            "enabled_connectors": ["mock"],
            "enabled_tools": {},
            "disabled_tools": {"mock": ["mcp__mock__not_real"]},
        },
    )

    assert response.status_code == 400
    assert "Unknown tool" in response.json()["detail"]


def test_mcp_extensions_thread_settings_reject_tool_map_for_disabled_connector():
    client = TestClient(app)

    response = client.put(
        "/api/mcp/extensions/threads/thread-api-tool-map-disabled-connector",
        json={
            "enabled_connectors": [],
            "enabled_tools": {"mock": ["mcp__mock__search_catalog"]},
            "disabled_tools": {},
        },
    )

    assert response.status_code == 400
    assert "requires connector to be enabled" in response.json()["detail"]


def test_mcp_extension_service_catalog_revision_tolerates_adapter_discovery_error():
    service = McpExtensionService()

    class BrokenAdapter:
        def status(self, manifest):
            return {"connector_id": manifest.connector_id, "status": "broken"}

        def discover(self, manifest):
            raise RuntimeError("boom")

    service.adapters["mock"] = BrokenAdapter()

    connectors = service.list_connectors()

    assert isinstance(service.catalog_revision(), str)
    mock = next(item for item in connectors if item["connector_id"] == "mock")
    assert mock["status"]["status"] == "error"
    assert mock["capability_counts"] == {"tools": 0, "resources": 0, "prompts": 0}


def test_mcp_extension_service_rejects_tool_selection_when_discovery_fails():
    service = McpExtensionService()

    class BrokenAdapter:
        def status(self, manifest):
            return {"connector_id": manifest.connector_id, "status": "broken"}

        def discover(self, manifest):
            raise RuntimeError("boom")

    service.adapters["mock"] = BrokenAdapter()

    try:
        service.save_thread_settings(
            thread_id="thread-broken-discovery",
            enabled_connectors=["mock"],
            enabled_tools={"mock": ["mcp__mock__search_catalog"]},
            disabled_tools={},
        )
    except ValueError as exc:
        assert "Cannot validate tools for mock" in str(exc)
    else:
        raise AssertionError("Expected ValueError")


def test_legacy_mcp_connectors_api_stays_mounted_during_frontend_migration():
    client = TestClient(app)

    response = client.get("/api/mcp/connectors")

    assert response.status_code == 200
