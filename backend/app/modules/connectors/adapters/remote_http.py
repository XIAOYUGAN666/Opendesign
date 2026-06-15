from __future__ import annotations

from typing import Any

from app.modules.connectors.models import CapabilityDescriptor, ConnectorManifest, ConnectorStatus


class RemoteHttpAdapter:
    def status(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        configured = bool(config.get("url") or manifest.runtime.url)
        return ConnectorStatus(
            connector_id=manifest.id,
            status="ready" if configured else "error",
            ready=configured,
            running=False,
            error=None if configured else "Remote MCP URL is not configured.",
        )

    def dependency_status(
        self, manifest: ConnectorManifest, config: dict[str, Any]
    ) -> dict[str, Any]:
        return {"ok": bool(config.get("url") or manifest.runtime.url)}

    def build_client_config(
        self, manifest: ConnectorManifest, config: dict[str, Any]
    ) -> dict[str, Any]:
        return {
            "transport": "http",
            "url": str(config.get("url") or manifest.runtime.url),
            "headers": dict(config.get("headers") or {}),
            "timeout_seconds": manifest.runtime.timeout_seconds,
        }

    def start(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        return ConnectorStatus(
            connector_id=manifest.id,
            status="error",
            running=False,
            error="remote_http connectors do not support local process lifecycle.",
        )

    def stop(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        return self.start(manifest, config)

    def restart(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        return self.start(manifest, config)

    async def discover(
        self, manifest: ConnectorManifest, config: dict[str, Any]
    ) -> list[CapabilityDescriptor]:
        from app.modules.connectors.discovery import discover_http_capabilities

        return await discover_http_capabilities(
            manifest,
            self.build_client_config(manifest, config),
        )

    def write_secret(self, manifest: ConnectorManifest, key: str, value: str) -> dict[str, Any]:
        return {"connector_id": manifest.id, "key": key, "configured": False}

    def logs(self, manifest: ConnectorManifest, lines: int) -> dict[str, Any]:
        return {"connector_id": manifest.id, "server_log": [], "runtime_log": []}
