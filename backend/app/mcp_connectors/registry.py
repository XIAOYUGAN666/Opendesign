from __future__ import annotations

from app.integrations.dlubal.rfem_mcp_server.manifest import (
    rfem_connector_manifest,
)
from app.mcp_connectors.models import ConnectorManifest


def built_in_connector_manifests() -> list[ConnectorManifest]:
    return [rfem_connector_manifest()]


def manifest_by_id(connector_id: str) -> ConnectorManifest | None:
    requested = str(connector_id or "").strip().lower()
    if not requested:
        return None
    for manifest in built_in_connector_manifests():
        if manifest.id.lower() == requested:
            return manifest
    return None

