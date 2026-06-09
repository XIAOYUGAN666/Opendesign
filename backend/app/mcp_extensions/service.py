from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from app.mcp_extensions.adapters import default_adapter_registry
from app.mcp_extensions.audit import McpAuditStore
from app.mcp_extensions.manifest import load_connector_manifests, merge_capability_descriptor
from app.mcp_extensions.models import CapabilityDescriptor, ConnectorManifest
from app.mcp_extensions.secrets import FileSecretStore
from app.mcp_extensions.settings_store import ThreadMcpSettingsStore


def _runtime_root() -> Path:
    return Path(__file__).resolve().parents[3] / ".langgraph_api" / "mcp-extensions"


class McpExtensionService:
    def __init__(
        self,
        *,
        settings_store: ThreadMcpSettingsStore | None = None,
        audit_store: McpAuditStore | None = None,
        secret_store: FileSecretStore | None = None,
    ) -> None:
        root = _runtime_root()
        self.manifests = {item.connector_id: item for item in load_connector_manifests()}
        self.adapters = default_adapter_registry()
        self.settings_store = settings_store or ThreadMcpSettingsStore(
            root / "thread-settings.sqlite"
        )
        self.audit_store = audit_store or McpAuditStore(root / "audit.sqlite")
        self.secret_store = secret_store or FileSecretStore(root / "secrets")

    def list_connectors(self) -> list[dict[str, Any]]:
        return [self.connector_view(manifest) for manifest in self.manifests.values()]

    def connector_view(self, manifest: ConnectorManifest) -> dict[str, Any]:
        capabilities, capability_error = self._capabilities_or_empty(manifest.connector_id)
        try:
            adapter = self.adapters[manifest.adapter_key]
            status = adapter.status(manifest)
        except Exception as exc:
            capability_error = capability_error or exc

        if capability_error is not None:
            status = {
                "connector_id": manifest.connector_id,
                "ready": False,
                "running": False,
                "auth_required": bool(manifest.auth_modes != ["none"]),
                "status": "error",
                "error": str(capability_error),
            }
            capabilities = {"tools": [], "resources": [], "prompts": []}
        counts = {
            "tools": len(capabilities["tools"]),
            "resources": len(capabilities["resources"]),
            "prompts": len(capabilities["prompts"]),
        }
        return {
            "connector_id": manifest.connector_id,
            "display_name": manifest.display_name,
            "vendor": manifest.vendor,
            "runtime_type": manifest.runtime_type,
            "transport": manifest.transport,
            "auth_modes": manifest.auth_modes,
            "display": manifest.display,
            "status": status,
            "capability_counts": counts,
            "custom_server_supported": False,
        }

    def capabilities(self, connector_id: str) -> dict[str, list[dict[str, Any]]]:
        manifest = self.manifests[connector_id]
        adapter = self.adapters[manifest.adapter_key]
        discovered = adapter.discover(manifest)
        tools = [
            self._descriptor_dict(
                merge_capability_descriptor(
                    connector_id=connector_id,
                    capability_type="tool",
                    name=str(item["name"]),
                    description=str(item.get("description") or ""),
                    input_schema=dict(item.get("input_schema") or {}),
                    override=manifest.tool_overrides.get(str(item["name"])),
                )
            )
            for item in discovered.get("tools", [])
        ]
        resources = [
            {"connector_id": connector_id, **item}
            for item in discovered.get("resources", [])
        ]
        prompts = [
            {"connector_id": connector_id, **item}
            for item in discovered.get("prompts", [])
        ]
        return {"tools": tools, "resources": resources, "prompts": prompts}

    def catalog_revision(self) -> str:
        payload = {
            connector_id: self._capabilities_or_empty(connector_id)[0]
            for connector_id in sorted(self.manifests)
        }
        serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16]

    def _capabilities_or_empty(
        self,
        connector_id: str,
    ) -> tuple[dict[str, list[dict[str, Any]]], Exception | None]:
        try:
            return self.capabilities(connector_id), None
        except Exception as exc:
            return {"tools": [], "resources": [], "prompts": []}, exc

    def thread_settings(self, thread_id: str):
        return self.settings_store.get(thread_id)

    def save_thread_settings(
        self,
        *,
        thread_id: str,
        enabled_connectors: list[str],
        enabled_tools: dict[str, list[str]],
        disabled_tools: dict[str, list[str]],
    ):
        self._validate_thread_settings(
            enabled_connectors=enabled_connectors,
            enabled_tools=enabled_tools,
            disabled_tools=disabled_tools,
        )
        return self.settings_store.save(
            thread_id=thread_id,
            enabled_connectors=enabled_connectors,
            enabled_tools=enabled_tools,
            disabled_tools=disabled_tools,
        )

    def _validate_thread_settings(
        self,
        *,
        enabled_connectors: list[str],
        enabled_tools: dict[str, list[str]],
        disabled_tools: dict[str, list[str]],
    ) -> None:
        connector_ids = set(self.manifests)
        for connector_id in enabled_connectors:
            if connector_id not in connector_ids:
                raise ValueError(f"Unknown connector: {connector_id}")

        configured_connectors = set(enabled_connectors)
        for tool_map_name, tool_map in {
            "enabled_tools": enabled_tools,
            "disabled_tools": disabled_tools,
        }.items():
            for connector_id, tool_names in tool_map.items():
                if connector_id not in connector_ids:
                    raise ValueError(f"Unknown connector: {connector_id}")
                if connector_id not in configured_connectors:
                    raise ValueError(
                        f"{tool_map_name}.{connector_id} requires connector to be enabled"
                    )
                capabilities, error = self._capabilities_or_empty(connector_id)
                if error is not None:
                    raise ValueError(
                        f"Cannot validate tools for {connector_id}: {error}"
                    ) from error
                known_tools = {item["canonical_name"] for item in capabilities.get("tools", [])}
                for tool_name in tool_names:
                    if tool_name not in known_tools:
                        raise ValueError(f"Unknown tool for {connector_id}: {tool_name}")

    def _descriptor_dict(self, descriptor: CapabilityDescriptor) -> dict[str, Any]:
        return {
            "type": descriptor.type,
            "connector_id": descriptor.connector_id,
            "name": descriptor.name,
            "canonical_name": descriptor.canonical_name,
            "description": descriptor.description,
            "input_schema": descriptor.input_schema,
            "risk_level": descriptor.risk_level,
            "requires_confirmation": descriptor.requires_confirmation,
            "enabled_by_default": descriptor.enabled_by_default,
            "display": descriptor.display,
        }


def mcp_extension_service() -> McpExtensionService:
    return McpExtensionService()
