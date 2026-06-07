from __future__ import annotations

import asyncio
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx

from app.agent.tools.mcp import load_mcp_tools
from app.agent.tools.registry import describe_tool
from app.mcp_connectors.config import ConnectorConfigStore
from app.mcp_connectors.lifecycle import PROCESS_MANAGER, ConnectorProcessManager
from app.mcp_connectors.models import ConnectorManifest, ConnectorUserConfig
from app.mcp_connectors.registry import built_in_connector_manifests, manifest_by_id
from app.mcp_connectors.secrets import dlubal_secret_status, write_dlubal_api_key
from app.mcp_connectors.sync import default_mcp_config_path, sync_connector_to_mcp_json


def _local_mcp_http_client_factory(
    headers: dict[str, str] | None = None,
    timeout: httpx.Timeout | None = None,
    auth: httpx.Auth | None = None,
) -> httpx.AsyncClient:
    kwargs: dict[str, Any] = {
        "follow_redirects": True,
        "trust_env": False,
        "timeout": timeout or httpx.Timeout(30.0, read=300.0),
    }
    if headers is not None:
        kwargs["headers"] = headers
    if auth is not None:
        kwargs["auth"] = auth
    return httpx.AsyncClient(**kwargs)


class ConnectorService:
    def __init__(
        self,
        *,
        config_store: ConnectorConfigStore | None = None,
        process_manager: ConnectorProcessManager | None = None,
        mcp_config_path: str | Path | None = None,
    ) -> None:
        self.config_store = config_store or ConnectorConfigStore()
        self.process_manager = process_manager or PROCESS_MANAGER
        self.mcp_config_path = (
            Path(mcp_config_path) if mcp_config_path is not None else default_mcp_config_path()
        )

    def list_connectors(self) -> list[dict[str, Any]]:
        return [self.connector_view(manifest) for manifest in built_in_connector_manifests()]

    def get_connector(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest_or_raise(connector_id)
        return self.connector_view(manifest)

    def enable(self, connector_id: str, updates: dict[str, Any] | None = None) -> dict[str, Any]:
        manifest = self._manifest_or_raise(connector_id)
        config = self._updated_config(manifest, updates or {}, enabled=True)
        self.config_store.save(config)
        sync_connector_to_mcp_json(manifest, config, self.mcp_config_path)
        return self.connector_view(manifest)

    def disable(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest_or_raise(connector_id)
        config = replace(self._config(manifest), enabled=False)
        self.config_store.save(config)
        sync_connector_to_mcp_json(manifest, config, self.mcp_config_path)
        return self.connector_view(manifest)

    def start(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest_or_raise(connector_id)
        config = self._config(manifest)
        status = self.process_manager.start(manifest, config)
        return self.connector_view(manifest, process_status=status)

    def stop(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest_or_raise(connector_id)
        status = self.process_manager.stop(manifest.id)
        return self.connector_view(manifest, process_status=status)

    def restart(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest_or_raise(connector_id)
        config = self._config(manifest)
        status = self.process_manager.restart(manifest, config)
        return self.connector_view(manifest, process_status=status)

    def write_secret(
        self,
        connector_id: str,
        *,
        key_name: str,
        api_key: str,
    ) -> dict[str, Any]:
        manifest = self._manifest_or_raise(connector_id)
        config = replace(self._config(manifest), key_name=key_name)
        self.config_store.save(config)
        result = write_dlubal_api_key(
            config_path=manifest.secret_config_path(),
            key_name=key_name,
            api_key=api_key,
        )
        return dict(result)

    async def discover_tools(self, connector_id: str) -> list[dict[str, Any]]:
        manifest = self._manifest_or_raise(connector_id)
        config = self._config(manifest)
        settings = SimpleNamespace(
            mcp_servers={
                manifest.id: {
                    "enabled": True,
                    "transport": "http",
                    "url": manifest.mcp_url(config),
                    "timeout_seconds": manifest.timeout_seconds,
                    "httpx_client_factory": _local_mcp_http_client_factory,
                }
            }
        )
        tools = await asyncio.wait_for(load_mcp_tools(settings), timeout=8)
        result: list[dict[str, Any]] = []
        for tool in tools:
            descriptor = describe_tool(tool)
            result.append(
                {
                    "name": descriptor.name,
                    "mcp_tool_name": getattr(tool, "metadata", {}).get("mcp_tool_name"),
                    "description": descriptor.description,
                    "risk_level": descriptor.risk_level,
                    "read_only": descriptor.read_only,
                    "requires_confirmation": descriptor.requires_confirmation,
                }
            )
        return result

    def connector_view(
        self,
        manifest: ConnectorManifest,
        *,
        process_status: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        config = self._config(manifest)
        process = process_status or self.process_manager.status(manifest.id)
        dependencies = self.dependency_status(manifest, config)
        secret = dlubal_secret_status(manifest.secret_config_path(), config.key_name)
        if process.get("running"):
            status = "running"
        elif not dependencies["ok"]:
            status = "dependency_missing"
        elif config.enabled:
            status = "enabled"
        else:
            status = "disabled"
        return {
            "id": manifest.id,
            "display_name": manifest.display_name,
            "vendor": manifest.vendor,
            "user_scope": True,
            "enabled": config.enabled,
            "status": status,
            "running": bool(process.get("running", False)),
            "pid": process.get("pid"),
            "url": manifest.mcp_url(config),
            "host": config.host,
            "port": config.port,
            "transport": "http",
            "module": manifest.module,
            "python": config.python,
            "key_name": config.key_name,
            "enable_script_tool": config.enable_script_tool,
            "requirements_path": str(manifest.requirements_path),
            "dependency_status": dependencies,
            "secret": secret,
            "last_error": process.get("error"),
        }

    def dependency_status(
        self,
        manifest: ConnectorManifest,
        config: ConnectorUserConfig,
    ) -> dict[str, Any]:
        python_exists = Path(config.python).exists()
        requirements_exists = manifest.requirements_path.exists()
        return {
            "ok": python_exists and requirements_exists,
            "python_exists": python_exists,
            "requirements_exists": requirements_exists,
            "install_command": (
                f"{config.python} -m pip install -r {manifest.requirements_path}"
            ),
        }

    def _updated_config(
        self,
        manifest: ConnectorManifest,
        updates: dict[str, Any],
        *,
        enabled: bool,
    ) -> ConnectorUserConfig:
        config = self._config(manifest)
        return replace(
            config,
            enabled=enabled,
            host=str(updates.get("host") or config.host),
            port=int(updates.get("port") or config.port),
            python=str(updates.get("python") or config.python),
            key_name=str(updates.get("key_name") or config.key_name),
            enable_script_tool=bool(
                updates.get("enable_script_tool", config.enable_script_tool)
            ),
        )

    def _config(self, manifest: ConnectorManifest) -> ConnectorUserConfig:
        return self.config_store.load(manifest.id, manifest)

    def _manifest_or_raise(self, connector_id: str) -> ConnectorManifest:
        manifest = manifest_by_id(connector_id)
        if manifest is None:
            raise KeyError(connector_id)
        return manifest


def connector_service() -> ConnectorService:
    return ConnectorService()
