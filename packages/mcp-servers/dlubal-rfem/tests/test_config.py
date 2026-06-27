from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from dlubal_rfem_mcp_server.config import Settings


RFEM_ENV_VARS = (
    "DLUBAL_RFEM_API_KEY",
    "DLUBAL_RFEM_API_KEY_NAME",
    "DLUBAL_RFEM_API_URL",
    "DLUBAL_RFEM_HISTORY_LIMIT",
)


@pytest.fixture(autouse=True)
def clean_rfem_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in RFEM_ENV_VARS:
        monkeypatch.delenv(name, raising=False)


def test_settings_read_shared_env_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DLUBAL_RFEM_API_KEY=file-secret\n"
        "DLUBAL_RFEM_API_KEY_NAME=desktop\n"
        "DLUBAL_RFEM_API_URL=localhost\n"
        "DLUBAL_RFEM_HISTORY_LIMIT=25\n",
        encoding="utf-8",
    )

    settings = Settings.load(env_file)

    assert settings.api_key.get_secret_value() == "file-secret"
    assert settings.api_key_name == "desktop"
    assert settings.api_url == "localhost"
    assert settings.history_limit == 25


def test_process_environment_overrides_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DLUBAL_RFEM_API_KEY=file-secret\n"
        "DLUBAL_RFEM_HISTORY_LIMIT=25\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DLUBAL_RFEM_API_KEY", "process-secret")
    monkeypatch.setenv("DLUBAL_RFEM_HISTORY_LIMIT", "50")

    settings = Settings.load(env_file)

    assert settings.api_key.get_secret_value() == "process-secret"
    assert settings.history_limit == 50


def test_settings_use_documented_rfem_executable_variable(tmp_path: Path) -> None:
    executable = tmp_path / "RFEM6.exe"
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DLUBAL_RFEM_API_KEY=secret\n"
        f"DLUBAL_RFEM_EXE_PATH={executable}\n",
        encoding="utf-8",
    )

    settings = Settings.load(env_file)

    assert settings.rfem_exe_path == executable


@pytest.mark.parametrize("value", [None, "", "   "])
def test_settings_reject_missing_or_empty_api_key(
    value: str | None, tmp_path: Path
) -> None:
    env_file = tmp_path / ".env"
    line = "" if value is None else f"DLUBAL_RFEM_API_KEY={value}\n"
    env_file.write_text(line, encoding="utf-8")

    with pytest.raises(ValueError, match="DLUBAL_RFEM_API_KEY") as exc_info:
        Settings.load(env_file)

    assert "file-secret" not in str(exc_info.value)


def test_settings_reject_missing_env_file(tmp_path: Path) -> None:
    env_file = tmp_path / "missing.env"

    with pytest.raises(ValueError, match="environment file not found"):
        Settings.load(env_file)


def test_settings_repr_redacts_api_key(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("DLUBAL_RFEM_API_KEY=top-secret\n", encoding="utf-8")

    settings = Settings.load(env_file)

    assert "top-secret" not in repr(settings)
    assert "top-secret" not in str(settings.model_dump())


def test_manifest_uses_final_provider_contract() -> None:
    manifest_path = Path(__file__).parents[1] / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert manifest["id"] == "dlubal-rfem-mcp_server"
    assert manifest.get("command") is None
    assert manifest["transport"] == {
        "type": "http",
        "endpointMode": "streamable_http",
        "host": "127.0.0.1",
        "portEnv": "PORT",
        "path": "/mcp",
    }
    assert len(manifest["tools"]) == 18

    required_fields = {
        "name",
        "displayName",
        "category",
        "risk",
        "enabledByDefault",
        "description",
        "interrupt",
    }
    assert all(required_fields <= tool.keys() for tool in manifest["tools"])

    tools = {tool["name"]: tool for tool in manifest["tools"]}
    assert tools["dlubal_rfem_start_rfem"]["interrupt"]["required"] is False
    assert tools["dlubal_rfem_run_rfem_script"]["interrupt"]["required"] is True
    assert tools["dlubal_rfem_run_rfem_script"]["enabledByDefault"] is False


def test_project_declares_rfem_6_14_0006_dlubal_api_dependency() -> None:
    pyproject_path = Path(__file__).parents[1] / "pyproject.toml"
    pyproject = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    dependencies = set(pyproject["project"]["dependencies"])

    assert {
        "dlubal.api==2.14.6",
        "pydantic==2.11.7",
        "protobuf_pydantic_gen==0.1.7",
        "protobuf_to_pydantic==0.3.3.1",
        "protogen==0.3.1",
        "starlette>=0.40",
        "uvicorn[standard]>=0.30",
    } <= dependencies
