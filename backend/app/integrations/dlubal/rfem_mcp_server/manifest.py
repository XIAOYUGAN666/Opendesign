from __future__ import annotations

from pathlib import Path

from app.mcp_connectors.models import ConnectorManifest


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[5]


def _rfem_venv_python_path() -> Path:
    return _repo_root() / ".run" / "venvs" / "rfem-mcp" / "Scripts" / "python.exe"


def _rfem_venv_dlubal_config_ini_path() -> Path:
    return (
        _repo_root()
        / ".run"
        / "venvs"
        / "rfem-mcp"
        / "Lib"
        / "site-packages"
        / "dlubal"
        / "api"
        / "config.ini"
    )


def rfem_connector_manifest() -> ConnectorManifest:
    repo_root = _repo_root()
    return ConnectorManifest(
        id="rfem",
        display_name="RFEM 6",
        vendor="Dlubal",
        module="app.integrations.dlubal.rfem_mcp_server",
        default_host="127.0.0.1",
        default_port=8000,
        default_transport="streamable-http",
        default_key_name="default",
        default_enable_script_tool=False,
        default_python=_rfem_venv_python_path(),
        requirements_path=repo_root / "backend" / "requirements-rfem.txt",
        secret_config_path_factory=_rfem_venv_dlubal_config_ini_path,
    )
