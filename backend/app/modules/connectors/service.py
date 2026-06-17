from __future__ import annotations

import json
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.modules.connectors.adapters.remote_http import RemoteHttpAdapter
from app.modules.connectors.adapters.rfem import RfemAdapter
from app.modules.connectors.catalog import build_catalog_revision, merge_discovered_capabilities
from app.modules.connectors.manifest import load_connector_manifests
from app.modules.connectors.models import CapabilityDescriptor, ConnectorManifest, ThreadMcpSettings
from app.modules.connectors.thread_settings import ThreadMcpSettingsStore
from app.platform.config import REPO_DIR


def default_runtime_root() -> Path:
    return REPO_DIR / ".run" / "mcp-runtime"


class McpRuntimeService:
    def __init__(self, *, runtime_root: str | Path | None = None) -> None:
        self.runtime_root = (
            Path(runtime_root) if runtime_root is not None else default_runtime_root()
        )
        self.manifests = {manifest.id: manifest for manifest in load_connector_manifests()}
        self.thread_store = ThreadMcpSettingsStore(self.runtime_root / "runtime.sqlite")
        self.adapters = {
            "rfem": RfemAdapter(runtime_root=self.runtime_root),
            "remote_http": RemoteHttpAdapter(),
        }
        self._catalog_cache: dict[str, list[CapabilityDescriptor]] = {}

    def list_connectors(self) -> list[dict[str, Any]]:
        return [self.connector_view(manifest.id) for manifest in self.manifests.values()]

    def connector_view(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        adapter = self._adapter(manifest)
        status = adapter.status(manifest, {})
        capabilities = self._catalog_cache.get(connector_id, [])
        return {
            "connector_id": manifest.id,
            "display_name": manifest.display_name,
            "vendor": manifest.vendor,
            "runtime_type": manifest.runtime.kind,
            "transport": manifest.runtime.default_transport,
            "auth_modes": manifest.auth.modes,
            "display": manifest.display,
            "status": asdict(status),
            "profiles": list(manifest.profiles),
            "capability_counts": {
                "tools": len([item for item in capabilities if item.type == "tool"]),
                "resources": len([item for item in capabilities if item.type == "resource"]),
                "prompts": len([item for item in capabilities if item.type == "prompt"]),
            },
        }

    def catalog_revision(self) -> str:
        parts = [
            build_catalog_revision(manifest, self._catalog_cache.get(manifest.id, []))
            for manifest in self.manifests.values()
        ]
        return "-".join(parts) if parts else ""

    def capabilities(self, connector_id: str) -> dict[str, list[dict[str, Any]]]:
        self._manifest(connector_id)
        capabilities = self._catalog_cache.get(connector_id, [])
        return {
            "tools": [asdict(item) for item in capabilities if item.type == "tool"],
            "resources": [asdict(item) for item in capabilities if item.type == "resource"],
            "prompts": [asdict(item) for item in capabilities if item.type == "prompt"],
        }

    def save_thread_settings(
        self,
        *,
        thread_id: str,
        catalog_revision: str,
        connectors: dict[str, dict[str, Any]],
    ):
        return self.thread_store.save(
            thread_id=thread_id,
            catalog_revision=catalog_revision,
            connectors=connectors,
        )

    def thread_settings(self, thread_id: str):
        return self.thread_store.get(thread_id)

    def save_mcp_storage(self, *, thread_id: str, servers: list[dict[str, Any]]) -> dict[str, Any]:
        cleaned = []
        for server in servers:
            cleaned.append(
                {
                    "id": str(server["id"]),
                    "name": str(server.get("name") or server["id"]),
                    "transport": str(server.get("transport") or "http"),
                    "url": str(server["url"]),
                    "auth": dict(server.get("auth") or {"type": "none"}),
                    "profile": str(server.get("profile") or "read_only"),
                    "connected": bool(server.get("connected", False)),
                }
            )
        path = self._mcp_storage_path(thread_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"servers": cleaned}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return {"servers": cleaned}

    def load_mcp_storage(self, thread_id: str) -> dict[str, Any]:
        path = self._mcp_storage_path(thread_id)
        if not path.exists():
            return {"servers": []}
        return json.loads(path.read_text(encoding="utf-8"))

    def langchain_mcp_client_config(self, thread_id: str) -> dict[str, dict[str, Any]]:
        storage = self.load_mcp_storage(thread_id)
        config: dict[str, dict[str, Any]] = {}
        for server in storage["servers"]:
            if not server.get("connected"):
                continue
            transport = server.get("transport")
            if transport in {"http", "streamable_http", "streamable-http"}:
                config[str(server["id"])] = {
                    "transport": "streamable_http",
                    "url": str(server["url"]),
                }
            elif transport == "sse":
                config[str(server["id"])] = {
                    "transport": "sse",
                    "url": str(server["url"]),
                }
        return config

    def skill_injections(self, settings: ThreadMcpSettings) -> list[dict[str, str]]:
        injections: list[dict[str, str]] = []
        for connector_id, connector_settings in settings.connectors.items():
            if not connector_settings.enabled:
                continue
            try:
                manifest = self._manifest(connector_id)
            except KeyError:
                continue
            if manifest.skill is None:
                continue
            profile = connector_settings.profile or next(iter(manifest.profiles), "read_only")
            profile_config = manifest.profiles.get(profile)
            level = manifest.skill.injection.get(profile)
            if not level and profile_config is not None:
                level = profile_config.skill_injection
            if not level:
                continue
            injections.append(
                {
                    "connector_id": connector_id,
                    "name": manifest.skill.name,
                    "level": level,
                }
            )
        return injections

    def write_secret(self, connector_id: str, key: str, value: str) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        return self._adapter(manifest).write_secret(manifest, key, value)

    def start(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        return asdict(self._adapter(manifest).start(manifest, {}))

    def stop(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        return asdict(self._adapter(manifest).stop(manifest, {}))

    def restart(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        return asdict(self._adapter(manifest).restart(manifest, {}))

    async def discover(self, connector_id: str) -> dict[str, list[dict[str, Any]]]:
        manifest = self._manifest(connector_id)
        discovered = await self._adapter(manifest).discover(manifest, {})
        self._catalog_cache[connector_id] = merge_discovered_capabilities(manifest, discovered)
        return self.capabilities(connector_id)

    def client_config(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        return self._adapter(manifest).build_client_config(manifest, {})

    def logs(self, connector_id: str, lines: int) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        return self._adapter(manifest).logs(manifest, lines)

    def _manifest(self, connector_id: str) -> ConnectorManifest:
        try:
            return self.manifests[connector_id]
        except KeyError as exc:
            raise KeyError(f"Unknown connector: {connector_id}") from exc

    def _adapter(self, manifest: ConnectorManifest):
        if manifest.runtime.adapter == "rfem":
            return self.adapters["rfem"]
        return self.adapters["remote_http"]

    def _mcp_storage_path(self, thread_id: str) -> Path:
        safe_thread_id = "".join(
            character if character.isalnum() or character in {"-", "_", "."} else "_"
            for character in str(thread_id)
        ).strip(".")
        return self.runtime_root / "mcp-storage" / f"{safe_thread_id or 'thread'}.json"


@lru_cache(maxsize=1)
def mcp_runtime_service() -> McpRuntimeService:
    return McpRuntimeService()
