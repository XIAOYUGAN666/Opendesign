from __future__ import annotations

import asyncio
import os
import shutil
from pathlib import Path
from typing import Any

from app.modules.connectors.logs import ConnectorLogStore
from app.modules.connectors.models import CapabilityDescriptor, ConnectorManifest, ConnectorStatus
from app.modules.connectors.process import LocalProcessManager
from app.modules.connectors.secrets import FileSecretStore
from app.platform.config import BACKEND_DIR, REPO_DIR


def _backend_root() -> Path:
    return BACKEND_DIR


def _repo_root() -> Path:
    return REPO_DIR


def _default_runtime_root() -> Path:
    return _repo_root() / ".run" / "mcp-runtime"


def _default_rfem_python() -> Path:
    python_name = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    return _repo_root() / ".run" / "venvs" / "rfem-mcp" / python_name


_DLUBAL_SCHEMA_SYNC_DIRS = (
    (Path("dlubal") / "pydantic_schema", Path("dlubal") / "pydantic_schema"),
    (Path("protobuf_to_pydantic"), Path("protobuf_to_pydantic")),
    (Path("protobuf_pydantic_gen"), Path("protobuf_pydantic_gen")),
)
_DLUBAL_SCHEMA_SYNC_DIST_PREFIXES = (
    "dlubal_pydantic_schema-",
    "protobuf_to_pydantic-",
    "protobuf_pydantic_gen-",
)


def _detect_rfem_exe(config: dict[str, Any]) -> str | None:
    configured = config.get("rfem_exe") or os.environ.get("RFEM_EXE_PATH")
    if configured:
        return str(configured)

    candidates = [
        Path(r"C:\Program Files\Dlubal\RFEM 6\bin\RFEM6.exe"),
        Path(r"C:\Program Files\Dlubal\RFEM 6.14\bin\RFEM6.exe"),
        Path(r"D:\APP\Dlubal\Dlubal\RFEM 6.14\bin\RFEM6.exe"),
    ]
    install_root = Path(r"D:\APP\Dlubal\Dlubal")
    if install_root.exists():
        candidates.extend(sorted(install_root.glob(r"RFEM 6*\bin\RFEM6.exe"), reverse=True))

    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return str(configured) if configured else None


def _site_packages_for_python(python: str | Path) -> Path:
    python_path = Path(python)
    if os.name == "nt" and python_path.parent.name.lower() == "scripts":
        return python_path.parent.parent / "Lib" / "site-packages"
    if python_path.parent.name == "bin":
        lib_root = python_path.parent.parent / "lib"
        matches = sorted(lib_root.glob("python*/site-packages"))
        if matches:
            return matches[-1]
    return python_path.parent.parent / "Lib" / "site-packages"


def _copy_runtime_package(source: Path, target: Path) -> None:
    if target.exists():
        shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        source,
        target,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
    )


def _sync_dlubal_schema_to_runtime(rfem_exe: str | None, python: str | Path) -> dict[str, Any]:
    if not rfem_exe:
        return {"ok": False, "reason": "rfem_exe_not_detected"}

    source_site_packages = Path(rfem_exe).parent / "Lib" / "site-packages"
    target_site_packages = _site_packages_for_python(python)
    source_schema = source_site_packages / "dlubal" / "pydantic_schema"
    if not source_schema.exists():
        return {
            "ok": False,
            "reason": "schema_source_missing",
            "source": str(source_schema),
        }
    if not target_site_packages.exists():
        return {
            "ok": False,
            "reason": "runtime_site_packages_missing",
            "target": str(target_site_packages),
        }

    copied: list[str] = []
    missing: list[str] = []
    for source_rel, target_rel in _DLUBAL_SCHEMA_SYNC_DIRS:
        source = source_site_packages / source_rel
        target = target_site_packages / target_rel
        if not source.exists():
            missing.append(str(source_rel))
            continue
        _copy_runtime_package(source, target)
        copied.append(str(target_rel).replace("\\", "/"))

    for prefix in _DLUBAL_SCHEMA_SYNC_DIST_PREFIXES:
        for target in target_site_packages.glob(f"{prefix}*.dist-info"):
            shutil.rmtree(target)
        for source in source_site_packages.glob(f"{prefix}*.dist-info"):
            _copy_runtime_package(source, target_site_packages / source.name)
            copied.append(source.name)

    return {
        "ok": not missing,
        "source": str(source_site_packages),
        "target": str(target_site_packages),
        "copied": copied,
        "missing": missing,
    }


def _sanitize_local_grpc_env(env: dict[str, str]) -> None:
    for key in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "GRPC_PROXY",
        "grpc_proxy",
    ):
        env.pop(key, None)
    no_proxy_hosts = "localhost,127.0.0.1,::1,127.0.0.0/8,::1/128"
    env["NO_PROXY"] = no_proxy_hosts
    env["no_proxy"] = no_proxy_hosts
    env["no_grpc_proxy"] = "localhost,127.0.0.1,::1"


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
        rfem_exe = _detect_rfem_exe(config)
        schema_source = (
            Path(rfem_exe).parent / "Lib" / "site-packages" / "dlubal" / "pydantic_schema"
            if rfem_exe
            else None
        )
        runtime_site_packages = _site_packages_for_python(configured_python)
        schema_target = runtime_site_packages / "dlubal" / "pydantic_schema"
        return {
            "ok": python_exists and requirements.exists() and schema_target.exists(),
            "python_exists": python_exists,
            "requirements_exists": requirements.exists(),
            "rfem_exe": rfem_exe,
            "schema_source_exists": bool(schema_source and schema_source.exists()),
            "schema_target_exists": schema_target.exists(),
            "schema_sync_target": str(schema_target),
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
        env["FASTMCP_CHECK_FOR_UPDATES"] = "off"
        rfem_exe = _detect_rfem_exe(config)
        if rfem_exe:
            env["RFEM_EXE_PATH"] = rfem_exe
            _sync_dlubal_schema_to_runtime(rfem_exe, python)
        _sanitize_local_grpc_env(env)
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
        from app.modules.connectors.discovery import discover_http_capabilities

        client_config = await asyncio.to_thread(self.build_client_config, manifest, config)
        return await discover_http_capabilities(
            manifest,
            client_config,
        )

    def write_secret(self, manifest: ConnectorManifest, key: str, value: str) -> dict[str, Any]:
        return self.secret_store.write_secret(manifest.id, key, value)

    def logs(self, manifest: ConnectorManifest, lines: int) -> dict[str, Any]:
        return self.log_store.tail(manifest.id, lines=lines)
