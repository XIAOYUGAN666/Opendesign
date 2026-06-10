from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from app.mcp_runtime.adapters.remote_http import RemoteHttpAdapter
from app.mcp_runtime.adapters.rfem import RfemAdapter
from app.mcp_runtime.catalog import build_catalog_revision, merge_discovered_capabilities
from app.mcp_runtime.discovery import mcp_client_connection_config
from app.mcp_runtime.manifest import load_connector_manifests
from app.mcp_runtime.models import CapabilityDescriptor, ConnectorStatus
from app.mcp_runtime.secrets import FileSecretStore


class FakeProcessManager:
    def __init__(self) -> None:
        self.command = None
        self.env = None
        self.cwd = None
        self.stdout_path = None
        self.stderr_path = None
        self.started = False

    def status(self, connector_id: str):
        return {"running": self.started, "pid": 123 if self.started else None}

    def start(self, connector_id: str, command, *, cwd, env, stdout_path, stderr_path):
        self.command = command
        self.env = env
        self.cwd = cwd
        self.stdout_path = stdout_path
        self.stderr_path = stderr_path
        self.started = True
        return {"running": True, "pid": 123}

    def stop(self, connector_id: str):
        self.started = False
        return {"running": False, "pid": None}


def test_catalog_merge_uses_annotations_and_manifest_overrides():
    manifest = load_connector_manifests()[0]
    discovered = [
        CapabilityDescriptor(
            type="tool",
            connector_id="rfem",
            name="health_check",
            canonical_name="mcp__rfem__health_check",
            annotations={"readOnlyHint": True},
        ),
        CapabilityDescriptor(
            type="tool",
            connector_id="rfem",
            name="calculate_all",
            canonical_name="mcp__rfem__calculate_all",
            annotations={"readOnlyHint": True},
        ),
        CapabilityDescriptor(
            type="tool",
            connector_id="rfem",
            name="run_rfem_script",
            canonical_name="mcp__rfem__run_rfem_script",
            annotations={"destructiveHint": True},
        ),
    ]

    catalog = merge_discovered_capabilities(manifest, discovered)
    by_name = {item.canonical_name: item for item in catalog}

    assert by_name["mcp__rfem__health_check"].risk_level == "read"
    assert by_name["mcp__rfem__health_check"].requires_confirmation is False
    assert by_name["mcp__rfem__calculate_all"].risk_level == "high"
    assert by_name["mcp__rfem__calculate_all"].requires_confirmation is True
    assert by_name["mcp__rfem__run_rfem_script"].disabled_by_default is True
    assert build_catalog_revision(manifest, catalog) == build_catalog_revision(
        manifest,
        catalog,
    )


def test_rfem_adapter_start_injects_api_key_and_internal_token(tmp_path: Path):
    manifest = load_connector_manifests()[0]
    process_manager = FakeProcessManager()
    secrets = FileSecretStore(tmp_path / "secrets")
    secrets.write_secret("rfem", "dlubal_api_key", "ak-dlubal")
    secrets.write_secret("rfem", "internal_token", "token-rfem")
    adapter = RfemAdapter(
        process_manager=process_manager,
        secret_store=secrets,
        runtime_root=tmp_path,
    )

    status = adapter.start(
        manifest,
        {"host": "127.0.0.1", "port": 8999, "python": "python.exe"},
    )

    assert isinstance(status, ConnectorStatus)
    assert status.running is True
    assert process_manager.command[:3] == [
        "python.exe",
        "-m",
        "app.integrations.dlubal.rfem_mcp_server",
    ]
    assert "--port" in process_manager.command
    assert "8999" in process_manager.command
    assert process_manager.env["RFEM_API_KEY"] == "ak-dlubal"
    assert process_manager.env["RFEM_MCP_INTERNAL_TOKEN"] == "token-rfem"
    assert Path(process_manager.cwd).name == "backend"


def test_rfem_adapter_start_defaults_to_rfem_runtime_venv(tmp_path: Path):
    manifest = load_connector_manifests()[0]
    process_manager = FakeProcessManager()
    secrets = FileSecretStore(tmp_path / "secrets")
    secrets.write_secret("rfem", "dlubal_api_key", "ak-dlubal")
    secrets.write_secret("rfem", "internal_token", "token-rfem")
    adapter = RfemAdapter(
        process_manager=process_manager,
        secret_store=secrets,
        runtime_root=tmp_path,
    )

    adapter.start(manifest, {"host": "127.0.0.1", "port": 8999})

    expected_python = (
        Path(__file__).resolve().parents[2]
        / ".run"
        / "venvs"
        / "rfem-mcp"
        / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    assert Path(process_manager.command[0]) == expected_python


def test_rfem_adapter_client_config_includes_auth_header(tmp_path: Path):
    manifest = load_connector_manifests()[0]
    secrets = FileSecretStore(tmp_path / "secrets")
    secrets.write_secret("rfem", "internal_token", "token-rfem")
    adapter = RfemAdapter(secret_store=secrets, runtime_root=tmp_path)

    config = adapter.build_client_config(manifest, {"host": "127.0.0.1", "port": 8999})

    assert config["transport"] == "http"
    assert config["url"] == "http://127.0.0.1:8999/mcp"
    assert config["headers"]["Authorization"] == "Bearer token-rfem"
    assert config["timeout_seconds"] == 1800


def test_remote_http_adapter_does_not_support_process_lifecycle():
    adapter = RemoteHttpAdapter()
    status = adapter.start(load_connector_manifests()[0], {})

    assert status.status == "error"
    assert status.running is False
    assert "remote_http" in str(status.error)


def test_discovery_client_config_converts_timeout_seconds_for_langchain():
    config = mcp_client_connection_config(
        {
            "transport": "http",
            "url": "http://127.0.0.1:8999/mcp",
            "headers": {"Authorization": "Bearer token-rfem"},
            "timeout_seconds": 1800,
        }
    )

    assert config["transport"] == "http"
    assert config["url"] == "http://127.0.0.1:8999/mcp"
    assert config["headers"]["Authorization"] == "Bearer token-rfem"
    assert config["timeout"] == timedelta(seconds=1800)
    assert "timeout_seconds" not in config
