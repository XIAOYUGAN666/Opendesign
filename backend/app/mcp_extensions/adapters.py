from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from app.integrations.mock_mcp.server import MOCK_PROMPTS, MOCK_RESOURCES, MOCK_TOOLS
from app.mcp_connectors.service import ConnectorService
from app.mcp_extensions.models import ConnectorManifest


class McpExtensionAdapter(Protocol):
    def status(self, manifest: ConnectorManifest) -> dict[str, object]:
        ...

    def discover(self, manifest: ConnectorManifest) -> dict[str, list[dict[str, object]]]:
        ...


@dataclass(slots=True)
class MockMcpAdapter:
    def status(self, manifest: ConnectorManifest) -> dict[str, object]:
        return {
            "connector_id": manifest.connector_id,
            "ready": True,
            "running": True,
            "auth_required": False,
            "status": "running",
        }

    def discover(self, manifest: ConnectorManifest) -> dict[str, list[dict[str, object]]]:
        return {
            "tools": list(MOCK_TOOLS),
            "resources": list(MOCK_RESOURCES),
            "prompts": list(MOCK_PROMPTS),
        }


@dataclass(slots=True)
class RfemAdapter:
    connector_service: ConnectorService = field(default_factory=ConnectorService)

    def status(self, manifest: ConnectorManifest) -> dict[str, object]:
        view = self.connector_service.get_connector("rfem")
        return {
            "connector_id": manifest.connector_id,
            "ready": view["status"] in {"enabled", "running"},
            "running": bool(view["running"]),
            "auth_required": not bool(view["secret"]["configured"]),
            "status": view["status"],
            "last_error": view.get("last_error"),
        }

    def discover(self, manifest: ConnectorManifest) -> dict[str, list[dict[str, object]]]:
        return {"tools": [], "resources": [], "prompts": []}


def default_adapter_registry() -> dict[str, McpExtensionAdapter]:
    return {"mock": MockMcpAdapter(), "rfem": RfemAdapter()}
