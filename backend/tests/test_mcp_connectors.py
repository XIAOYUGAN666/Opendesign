from __future__ import annotations

import asyncio
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from langchain_core.tools import StructuredTool

from app.agent.tools.mcp import McpToolProvider
from app.api.app import app
from app.mcp_connectors.config import ConnectorConfigStore, ConnectorUserConfig
from app.mcp_connectors.lifecycle import ConnectorProcessManager
from app.mcp_connectors.registry import built_in_connector_manifests
from app.mcp_connectors.secrets import dlubal_secret_status, write_dlubal_api_key
from app.mcp_connectors.sync import sync_connector_to_mcp_json


def test_rfem_manifest_describes_adapter_defaults():
    manifests = {manifest.id: manifest for manifest in built_in_connector_manifests()}

    rfem = manifests["rfem"]
    repo_root = Path(__file__).resolve().parents[2]

    assert rfem.display_name == "RFEM 6"
    assert rfem.vendor == "Dlubal"
    assert rfem.module == "app.integrations.dlubal.rfem_mcp_server"
    assert rfem.default_host == "127.0.0.1"
    assert rfem.default_port == 8000
    assert rfem.default_transport == "streamable-http"
    assert rfem.default_key_name == "default"
    assert rfem.default_enable_script_tool is False
    assert rfem.secret_config_path() == (
        repo_root
        / ".run"
        / "venvs"
        / "rfem-mcp"
        / "Lib"
        / "site-packages"
        / "dlubal"
        / "api"
        / "config.ini"
    )
    assert rfem.requirements_path.name == "requirements-rfem.txt"
    assert "dlubal.api==2.14.6" in rfem.requirements_path.read_text(encoding="utf-8")


def test_connector_config_store_saves_local_preferences_and_sync_preserves_mcp_json(
    tmp_path: Path,
):
    config_path = tmp_path / "connectors.json"
    mcp_path = tmp_path / "mcp.json"
    python_path = tmp_path / "rfem-python.exe"
    python_path.write_text("", encoding="utf-8")
    mcp_path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "docs": {
                        "url": "http://127.0.0.1:18000/mcp",
                        "transport": "http",
                        "enabled": True,
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    rfem = {manifest.id: manifest for manifest in built_in_connector_manifests()}["rfem"]
    store = ConnectorConfigStore(config_path)

    config = ConnectorUserConfig(
        id="rfem",
        enabled=True,
        host="127.0.0.1",
        port=18080,
        python=str(python_path),
        key_name="opendesign",
        enable_script_tool=True,
    )
    store.save(config)
    sync_connector_to_mcp_json(rfem, config, mcp_path)

    saved_config = json.loads(config_path.read_text(encoding="utf-8"))
    saved_mcp = json.loads(mcp_path.read_text(encoding="utf-8"))
    assert saved_config["connectors"]["rfem"]["key_name"] == "opendesign"
    assert "api_key" not in json.dumps(saved_config)
    assert saved_mcp["mcpServers"]["docs"]["enabled"] is True
    assert saved_mcp["mcpServers"]["rfem"] == {
        "url": "http://127.0.0.1:18080/mcp",
        "transport": "http",
        "enabled": True,
        "timeout_seconds": 60,
    }


def test_dlubal_secret_write_returns_only_redacted_status(tmp_path: Path):
    config_ini = tmp_path / "Dlubal" / "api" / "config.ini"

    result = write_dlubal_api_key(
        config_path=config_ini,
        key_name="opendesign",
        api_key="REAL-DLUBAL-KEY",
    )
    status = dlubal_secret_status(config_ini, "opendesign")

    assert result == {
        "configured": True,
        "key_name": "opendesign",
        "config_path": str(config_ini),
    }
    assert status == result
    assert "REAL-DLUBAL-KEY" in config_ini.read_text(encoding="utf-8")
    assert "REAL-DLUBAL-KEY" not in json.dumps(result)


def test_process_manager_start_builds_rfem_module_command(monkeypatch, tmp_path: Path):
    python_path = tmp_path / "python.exe"
    python_path.write_text("", encoding="utf-8")
    rfem = {manifest.id: manifest for manifest in built_in_connector_manifests()}["rfem"]
    config = ConnectorUserConfig(
        id="rfem",
        enabled=True,
        host="127.0.0.1",
        port=18081,
        python=str(python_path),
        key_name="opendesign",
        enable_script_tool=True,
    )
    popen_calls: list[dict[str, object]] = []

    class FakeProcess:
        pid = 4321

        def poll(self):
            return None

    def fake_popen(command, **kwargs):
        popen_calls.append({"command": command, **kwargs})
        return FakeProcess()

    monkeypatch.setattr("app.mcp_connectors.lifecycle.subprocess.Popen", fake_popen)
    manager = ConnectorProcessManager()

    status = manager.start(rfem, config)

    assert status["running"] is True
    assert status["pid"] == 4321
    assert popen_calls[0]["command"] == [
        str(python_path),
        "-m",
        "app.integrations.dlubal.rfem_mcp_server",
        "--host",
        "127.0.0.1",
        "--port",
        "18081",
        "--transport",
        "streamable-http",
        "--key-name",
        "opendesign",
        "--enable-script-tool",
    ]
    env = popen_calls[0]["env"]
    assert isinstance(env, dict)
    assert str(Path(__file__).resolve().parents[1]) in env["PYTHONPATH"]


def test_user_mcp_connector_api_lists_rfem_and_writes_secret(
    monkeypatch,
    tmp_path: Path,
):
    import app.integrations.dlubal.rfem_mcp_server.manifest as rfem_manifest_module

    fake_repo_root = tmp_path / "repo"
    package_config_ini = (
        fake_repo_root
        / ".run"
        / "venvs"
        / "rfem-mcp"
        / "Lib"
        / "site-packages"
        / "dlubal"
        / "api"
        / "config.ini"
    )
    monkeypatch.setenv("OPENDESIGN_MCP_CONNECTORS_CONFIG", str(tmp_path / "connectors.json"))
    monkeypatch.setenv("OPENDESIGN_MCP_CONFIG_PATH", str(tmp_path / "mcp.json"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "localapp"))
    monkeypatch.setattr(rfem_manifest_module, "_repo_root", lambda: fake_repo_root)
    client = TestClient(app)

    list_response = client.get("/api/mcp/connectors")
    secret_response = client.post(
        "/api/mcp/connectors/rfem/secrets",
        json={"key_name": "opendesign", "api_key": "REAL-DLUBAL-KEY"},
    )
    admin_response = client.get("/api/admin/mcp/rfem")

    assert list_response.status_code == 200
    assert list_response.json()["items"][0]["id"] == "rfem"
    assert list_response.json()["items"][0]["user_scope"] is True
    assert secret_response.status_code == 200
    assert secret_response.json()["configured"] is True
    assert "REAL-DLUBAL-KEY" not in secret_response.text
    assert "REAL-DLUBAL-KEY" in package_config_ini.read_text(encoding="utf-8")
    assert not (tmp_path / "localapp" / "Dlubal" / "api" / "config.ini").exists()
    assert admin_response.status_code == 404


def test_discover_tools_does_not_resolve_paths_on_event_loop(monkeypatch):
    def search_docs(query: str) -> str:
        return f"found {query}"

    raw_tool = StructuredTool.from_function(
        func=search_docs,
        name="health_check",
        description="Returns connector health",
    )
    raw_tool.metadata = {"readOnlyHint": True, "mcp_tool_name": "health_check"}

    async def fake_load_mcp_tools(_settings):
        server_config = _settings.mcp_servers["rfem"]
        assert "httpx_client_factory" in server_config
        async with server_config["httpx_client_factory"]() as client:
            assert client._trust_env is False
        return [raw_tool]

    def fail_getcwd():
        raise RuntimeError("os.getcwd is blocked on the event loop")

    monkeypatch.setattr("app.mcp_connectors.service.load_mcp_tools", fake_load_mcp_tools)
    client = TestClient(app)

    with monkeypatch.context() as blocked:
        blocked.setattr("os.getcwd", fail_getcwd)
        response = client.get("/api/mcp/connectors/rfem/tools")

    assert response.status_code == 200
    assert response.json()["items"][0]["mcp_tool_name"] == "health_check"


def test_mcp_tool_provider_reloads_mcp_json_when_file_mtime_changes(
    monkeypatch,
    tmp_path: Path,
):
    mcp_path = tmp_path / "mcp.json"
    mcp_path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "docs": {
                        "enabled": False,
                        "transport": "http",
                        "url": "http://127.0.0.1:18000/mcp",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    calls: list[dict] = []

    def search_docs(query: str) -> str:
        return f"found {query}"

    raw_tool = StructuredTool.from_function(
        func=search_docs,
        name="search_docs",
        description="Search docs",
    )
    raw_tool.metadata = {"readOnlyHint": True}

    class FakeClient:
        def __init__(self, servers):
            calls.append(servers)

        async def get_tools(self, server_name: str | None = None):
            return [raw_tool]

    monkeypatch.setattr("app.agent.tools.mcp.MultiServerMCPClient", FakeClient)
    settings = SimpleNamespace(mcp_servers={}, mcp_config_path=mcp_path)
    provider = McpToolProvider(settings)

    first_tools = asyncio.run(
        provider.tools_for_state({"mcp_enabled_servers": ["docs"]})
    )
    time.sleep(0.02)
    mcp_path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "docs": {
                        "enabled": False,
                        "transport": "http",
                        "url": "http://127.0.0.1:18001/mcp",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    os.utime(mcp_path, None)
    second_tools = asyncio.run(
        provider.tools_for_state({"mcp_enabled_servers": ["docs"]})
    )

    assert [tool.name for tool in first_tools] == ["mcp__docs__search_docs"]
    assert [tool.name for tool in second_tools] == ["mcp__docs__search_docs"]
    assert calls[0]["docs"]["url"] == "http://127.0.0.1:18000/mcp"
    assert calls[1]["docs"]["url"] == "http://127.0.0.1:18001/mcp"
