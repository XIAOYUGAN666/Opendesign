from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

from app.mcp_runtime.logs import ConnectorLogStore
from app.mcp_runtime.models import CapabilityDescriptor, ConnectorManifest, ConnectorStatus
from app.mcp_runtime.process import LocalProcessManager
from app.mcp_runtime.secrets import FileSecretStore


def _backend_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _repo_root() -> Path:
    return _backend_root().parent


def _default_runtime_root() -> Path:
    return _repo_root() / ".run" / "mcp-runtime"


def _default_rfem_python() -> Path:
    python_name = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    return _repo_root() / ".run" / "venvs" / "rfem-mcp" / python_name


class RfemAdapter:
    def __init__(
        self,
        *,
        process_manager: Any | None = None,
        secret_store: FileSecretStore | None = None,
        log_store: ConnectorLogStore | None = None,
        runtime_root: str | Path | None = None,
    ) -> None:
        self.runtime_root = (
            Path(runtime_root) if runtime_root is not None else _default_runtime_root()
        )
        self.process_manager = process_manager or LocalProcessManager()
        self.secret_store = secret_store or FileSecretStore(self.runtime_root / "secrets")
        self.log_store = log_store or ConnectorLogStore(self.runtime_root / "logs")

    def status(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        process = self.process_manager.status(manifest.id)
        running = bool(process.get("running"))
        return ConnectorStatus(
            connector_id=manifest.id,
            status="ready" if running else "stopped",
            ready=running,
            running=running,
            pid=process.get("pid"),
            auth_required=self.secret_store.read_secret(manifest.id, "dlubal_api_key") is None,
        )

    def dependency_status(
        self, manifest: ConnectorManifest, config: dict[str, Any]
    ) -> dict[str, Any]:
        configured_python = str(
            config.get("python") or manifest.runtime.python or _default_rfem_python()
        )
        python_exists = bool(configured_python) and Path(configured_python).exists()
        requirements = _backend_root() / "requirements-rfem.txt"
        return {
            "ok": python_exists and requirements.exists(),
            "python_exists": python_exists,
            "requirements_exists": requirements.exists(),
            "install_command": f"{configured_python or 'python'} -m pip install -r {requirements}",
        }

    def build_client_config(
        self, manifest: ConnectorManifest, config: dict[str, Any]
    ) -> dict[str, Any]:
        host = str(config.get("host") or manifest.runtime.default_host)
        port = int(config.get("port") or manifest.runtime.default_port)
        path = str(config.get("path") or manifest.runtime.default_path)
        token = self.secret_store.read_secret(manifest.id, "internal_token")
        headers = {}
        if token:
            headers[manifest.auth.internal_header] = f"{manifest.auth.internal_scheme} {token}"
        return {
            "transport": "http",
            "url": f"http://{host}:{port}{path}",
            "headers": headers,
            "timeout_seconds": manifest.runtime.timeout_seconds,
        }

    def _log_path(self, connector_id: str, stream: str) -> Path:
        return self.log_store.log_path(connector_id, stream)

    def start(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        api_key = self.secret_store.read_secret(manifest.id, "dlubal_api_key")
        internal_token = self.secret_store.read_secret(manifest.id, "internal_token")
        if not api_key:
            return ConnectorStatus(
                connector_id=manifest.id,
                status="error",
                auth_required=True,
                error="RFEM Dlubal API key is not configured.",
            )
        if not internal_token:
            self.secret_store.write_secret(manifest.id, "internal_token", os.urandom(24).hex())
            internal_token = self.secret_store.read_secret(manifest.id, "internal_token")
        python = str(config.get("python") or manifest.runtime.python or _default_rfem_python())
        host = str(config.get("host") or manifest.runtime.default_host)
        port = int(config.get("port") or manifest.runtime.default_port)
        command = [
            python,
            "-m",
            str(manifest.runtime.module),
            "--host",
            host,
            "--port",
            str(port),
            "--transport",
            manifest.runtime.default_transport,
            "--require-auth",
        ]
        backend_root = _backend_root()
        env = os.environ.copy()
        env["RFEM_API_KEY"] = api_key
        env["RFEM_API_KEY_NAME"] = str(config.get("key_name") or "default")
        env["RFEM_MCP_INTERNAL_TOKEN"] = str(internal_token)
        existing_path = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{backend_root}{os.pathsep}{existing_path}" if existing_path else str(backend_root)
        )
        result = self.process_manager.start(
            manifest.id,
            command,
            cwd=backend_root,
            env=env,
            stdout_path=self._log_path(manifest.id, "server"),
            stderr_path=self._log_path(manifest.id, "server"),
        )
        return ConnectorStatus(
            connector_id=manifest.id,
            status="running_discovering",
            ready=False,
            running=bool(result.get("running")),
            pid=result.get("pid"),
        )

    def stop(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        result = self.process_manager.stop(manifest.id)
        return ConnectorStatus(
            connector_id=manifest.id,
            status="stopped",
            ready=False,
            running=bool(result.get("running")),
            pid=result.get("pid"),
        )

    def restart(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        self.stop(manifest, config)
        return self.start(manifest, config)

    async def discover(
        self, manifest: ConnectorManifest, config: dict[str, Any]
    ) -> list[CapabilityDescriptor]:
        from app.mcp_runtime.discovery import discover_http_capabilities

        client_config = await asyncio.to_thread(self.build_client_config, manifest, config)
        return await discover_http_capabilities(
            manifest,
            client_config,
        )

    def write_secret(self, manifest: ConnectorManifest, key: str, value: str) -> dict[str, Any]:
        return self.secret_store.write_secret(manifest.id, key, value)

    def logs(self, manifest: ConnectorManifest, lines: int) -> dict[str, Any]:
        return self.log_store.tail(manifest.id, lines=lines)
