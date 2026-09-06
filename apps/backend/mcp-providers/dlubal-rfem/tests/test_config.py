from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from dlubal_rfem_mcp import settings as settings_module
from dlubal_rfem_mcp.settings import Settings, find_dlubal_exe


RFEM_ENV_VARS = (
    "DLUBAL_API_KEY",
    "DLUBAL_RFEM_API_KEY",
    "DLUBAL_RFEM_API_KEY_NAME",
    "DLUBAL_RFEM_API_URL",
    "DLUBAL_RFEM_API_PORT",
    "DLUBAL_RFEM_EXE_PATH",
    "LOCALAPPDATA",
    "OPENDESIGN_ENV_FILE",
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
        "DLUBAL_RFEM_API_PORT=9000\n",
        encoding="utf-8",
    )

    settings = Settings.load(env_file)

    assert settings.api_key.get_secret_value() == "file-secret"
    assert settings.api_key_name == "desktop"
    assert settings.api_url == "localhost"
    assert settings.api_port == 9000
    assert set(Settings.model_fields) == {
        "api_key",
        "api_key_name",
        "api_url",
        "api_port",
        "rfem_exe_path",
    }


def test_settings_loads_the_provider_env_file_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("DLUBAL_RFEM_API_KEY=provider-secret\n", encoding="utf-8")
    monkeypatch.setattr(settings_module, "DEFAULT_ENV_FILE", env_file)

    settings = Settings.load()

    assert settings.api_key.get_secret_value() == "provider-secret"
    assert Settings.model_config["env_file"] == ".env"


def test_settings_does_not_read_the_retired_environment_file_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider_env = tmp_path / ".env"
    retired_env = tmp_path / "retired.env"
    provider_env.write_text("DLUBAL_RFEM_API_KEY=provider-secret\n", encoding="utf-8")
    retired_env.write_text("DLUBAL_RFEM_API_KEY=retired-secret\n", encoding="utf-8")
    monkeypatch.setattr(settings_module, "DEFAULT_ENV_FILE", provider_env)
    monkeypatch.setenv("OPENDESIGN_ENV_FILE", str(retired_env))

    settings = Settings.load()

    assert settings.api_key.get_secret_value() == "provider-secret"


def test_settings_exposes_only_rfem_runtime_configuration(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DLUBAL_RFEM_API_KEY=file-secret\n",
        encoding="utf-8",
    )

    Settings.load(env_file)

    assert set(Settings.model_fields) == {
        "api_key",
        "api_key_name",
        "api_url",
        "api_port",
        "rfem_exe_path",
    }


def test_process_environment_overrides_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DLUBAL_RFEM_API_KEY=file-secret\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DLUBAL_RFEM_API_KEY", "process-secret")

    settings = Settings.load(env_file)

    assert settings.api_key.get_secret_value() == "process-secret"


def test_settings_ignores_dlubal_api_key_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DLUBAL_RFEM_API_KEY_NAME=desktop\n"
        f"DLUBAL_RFEM_EXE_PATH={tmp_path / 'missing' / 'RFEM6.exe'}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DLUBAL_API_KEY", "official-secret")

    with pytest.raises(ValueError, match="DLUBAL_RFEM_API_KEY"):
        Settings.load(env_file)


def test_settings_falls_back_to_local_app_data_config_ini(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_dir = tmp_path / "AppData/Local/Dlubal/api"
    config_dir.mkdir(parents=True)
    (config_dir / "config.ini").write_text(
        "[api_keys]\n"
        "desktop=ini-secret\n",
        encoding="utf-8",
    )
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DLUBAL_RFEM_API_KEY_NAME=desktop\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "AppData/Local"))

    settings = Settings.load(env_file)

    assert settings.api_key.get_secret_value() == "ini-secret"


def test_settings_falls_back_to_legacy_install_config_ini_from_rfem_exe_path(
    tmp_path: Path,
) -> None:
    rfem_exe = tmp_path / "RFEM 6.14/bin/RFEM6.exe"
    config_dir = rfem_exe.parent / "Lib/site-packages/dlubal/api"
    config_dir.mkdir(parents=True)
    rfem_exe.write_text("", encoding="utf-8")
    (config_dir / "config.ini").write_text(
        "[api_keys]\n"
        "desktop=legacy-secret\n",
        encoding="utf-8",
    )
    env_file = tmp_path / ".env"
    env_file.write_text(
        "DLUBAL_RFEM_API_KEY_NAME=desktop\n"
        f"DLUBAL_RFEM_EXE_PATH={rfem_exe}\n",
        encoding="utf-8",
    )

    settings = Settings.load(env_file)

    assert settings.api_key.get_secret_value() == "legacy-secret"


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
    key_line = "" if value is None else f"DLUBAL_RFEM_API_KEY={value}\n"
    env_file.write_text(
        key_line + f"DLUBAL_RFEM_EXE_PATH={tmp_path / 'missing' / 'RFEM6.exe'}\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="DLUBAL_RFEM_API_KEY") as exc_info:
        Settings.load(env_file)

    assert "file-secret" not in str(exc_info.value)


def test_settings_uses_process_environment_when_explicit_env_file_is_absent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / "missing.env"
    monkeypatch.setenv("DLUBAL_RFEM_API_KEY", "process-secret")

    settings = Settings.load(env_file)

    assert settings.api_key.get_secret_value() == "process-secret"


def test_settings_repr_redacts_api_key(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("DLUBAL_RFEM_API_KEY=top-secret\n", encoding="utf-8")

    settings = Settings.load(env_file)

    assert "top-secret" not in repr(settings)
    assert "top-secret" not in str(settings.model_dump())


def test_project_declares_rfem_6_14_0013_dlubal_api_dependency() -> None:
    pyproject_path = Path(__file__).parents[1] / "pyproject.toml"
    pyproject = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    dependencies = set(pyproject["project"]["dependencies"])

    assert {
        "dlubal.api==2.14.13",
        "pydantic==2.11.7",
        "protobuf>=5,<7",
        "starlette>=0.40",
        "uvicorn[standard]>=0.30",
    } <= dependencies
    assert "protobuf_pydantic_gen==0.1.7" not in dependencies
    assert "protobuf_to_pydantic==0.3.3.1" not in dependencies
    assert "protogen==0.3.1" not in dependencies


def test_project_uses_a_role_based_distribution_name() -> None:
    pyproject_path = Path(__file__).parents[1] / "pyproject.toml"
    pyproject = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))

    assert pyproject["project"]["name"] == "dlubal-rfem-mcp"


def test_schema_install_script_derives_the_provider_venv_from_its_location() -> None:
    script = (
        Path(__file__).parents[5] / "scripts" / "install-dlubal-pydantic-schema.ps1"
    ).read_text(encoding="utf-8")

    assert "D:\\AI\\Opendesign" not in script
    assert "$PSScriptRoot" in script


def test_project_uses_patched_fastmcp_3_dependency() -> None:
    pyproject_path = Path(__file__).parents[1] / "pyproject.toml"
    pyproject = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    dependencies = set(pyproject["project"]["dependencies"])

    assert "fastmcp>=3.4.3,<4" in dependencies
    assert "fastmcp>=2.13,<3" not in dependencies


def test_rfem_install_fallback_uses_numeric_natural_sort(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    candidates = [
        r"C:\Program Files\Dlubal\RFEM 6.9\bin\RFEM6.exe",
        r"C:\Program Files\Dlubal\RFEM 6.10\bin\RFEM6.exe",
    ]
    monkeypatch.setattr("dlubal_rfem_mcp.settings.glob.glob", lambda pattern: candidates)
    monkeypatch.setattr(Path, "exists", lambda self: True)

    discovered = find_dlubal_exe("RFEM 6", "RFEM6.exe", "missing-registry")

    assert discovered == Path(candidates[1])
