from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from app.modules.connectors.adapters.remote_http import RemoteHttpAdapter
from app.modules.connectors.adapters.rfem import RfemAdapter
from app.modules.connectors.catalog import build_catalog_revision, merge_discovered_capabilities
from app.modules.connectors.discovery import mcp_client_connection_config
from app.modules.connectors.manifest import load_connector_manifests
from app.modules.connectors.models import CapabilityDescriptor, ConnectorStatus
from app.modules.connectors.secrets import FileSecretStore


def _project_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "langgraph.json").is_file():
            return parent
    raise AssertionError("Could not locate project root")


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
    assert by_name["mcp__rfem__calculate_all"].requires_confirmation is False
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
        {
            "host": "127.0.0.1",
            "port": 8999,
            "python": "python.exe",
            "rfem_exe": str(tmp_path / "RFEM6.exe"),
        },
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
    assert process_manager.env["FASTMCP_CHECK_FOR_UPDATES"] == "off"
    assert process_manager.env["RFEM_EXE_PATH"] == str(tmp_path / "RFEM6.exe")
    assert "HTTPS_PROXY" not in process_manager.env
    assert process_manager.env["NO_PROXY"] == "localhost,127.0.0.1,::1,127.0.0.0/8,::1/128"
    assert process_manager.env["no_grpc_proxy"] == "localhost,127.0.0.1,::1"
    assert Path(process_manager.cwd).name == "backend"


def test_rfem_adapter_start_syncs_dlubal_schema_to_runtime_venv(tmp_path: Path):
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

    rfem_exe = tmp_path / "RFEM 6.14" / "bin" / "RFEM6.exe"
    source_site_packages = rfem_exe.parent / "Lib" / "site-packages"
    source_schema = source_site_packages / "dlubal" / "pydantic_schema"
    source_schema_cache = source_schema / "__pycache__"
    source_schema_cache.mkdir(parents=True)
    (source_schema / "__init__.py").write_text("", encoding="utf-8")
    (source_schema / "node_p2p.py").write_text("class Node: pass\n", encoding="utf-8")
    (source_schema_cache / "node.cpython-312.pyc").write_bytes(b"cache")
    for package_name in ("protobuf_to_pydantic", "protobuf_pydantic_gen"):
        package = source_site_packages / package_name
        package.mkdir(parents=True)
        (package / "__init__.py").write_text("", encoding="utf-8")
    for dist_name in (
        "dlubal_pydantic_schema-9.8.9.dist-info",
        "protobuf_to_pydantic-0.3.3.1.dist-info",
        "protobuf_pydantic_gen-0.1.7.dist-info",
    ):
        dist = source_site_packages / dist_name
        dist.mkdir(parents=True)
        (dist / "METADATA").write_text("Name: test\n", encoding="utf-8")
    rfem_exe.touch()

    python = tmp_path / "venv" / "Scripts" / "python.exe"
    target_site_packages = python.parent.parent / "Lib" / "site-packages"
    target_schema = target_site_packages / "dlubal" / "pydantic_schema"
    target_schema.mkdir(parents=True)
    (target_schema / "stale.py").write_text("stale\n", encoding="utf-8")
    python.parent.mkdir(parents=True, exist_ok=True)
    python.touch()

    adapter.start(
        manifest,
        {
            "host": "127.0.0.1",
            "port": 8999,
            "python": str(python),
            "rfem_exe": str(rfem_exe),
        },
    )

    assert (target_schema / "node_p2p.py").exists()
    assert not (target_schema / "stale.py").exists()
    assert not (target_schema / "__pycache__").exists()
    assert (target_site_packages / "protobuf_to_pydantic" / "__init__.py").exists()
    assert (target_site_packages / "protobuf_pydantic_gen" / "__init__.py").exists()
    assert (target_site_packages / "dlubal_pydantic_schema-9.8.9.dist-info" / "METADATA").exists()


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
        _project_root()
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
