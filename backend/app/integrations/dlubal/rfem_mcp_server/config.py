from __future__ import annotations

import configparser
import os
import sys
from dataclasses import dataclass, replace
from pathlib import Path

DEFAULT_RFEM_EXE = r"C:\Program Files\Dlubal\RFEM 6\bin\RFEM6.exe"


@dataclass(frozen=True, slots=True)
class RFEMServerSettings:
    api_key: str | None = None
    api_key_name: str = "default"
    api_url: str = "localhost"
    config_path: str | Path | None = Path("dlubal/api")
    rfem_exe: str = DEFAULT_RFEM_EXE

    host: str = "127.0.0.1"
    port: int = 8000
    transport: str = "streamable-http"
    path: str = "/mcp"

    require_auth: bool = False
    allowed_client_keys: tuple[str, ...] = ()
    rate_limit_rpm: int | None = None

    log_level: str = "INFO"
    log_json: bool = True
    enable_script_tool: bool = False

    def with_resolved_api_key(self) -> RFEMServerSettings:
        return replace(
            self,
            api_key=load_dlubal_api_key(self.api_key, self.api_key_name, self.config_path),
        )

    def validate_auth_settings(self) -> RFEMServerSettings:
        if self.require_auth and not self.allowed_client_keys:
            raise ValueError(
                "MCP authentication requires at least one allowed client key. "
                "Pass --allowed-client-key or set RFEM_MCP_ALLOWED_CLIENT_KEYS."
            )
        return self


def parse_client_keys(raw_values: list[str] | tuple[str, ...] | str | None) -> tuple[str, ...]:
    if raw_values is None:
        return ()
    if isinstance(raw_values, str):
        values = [raw_values]
    else:
        values = list(raw_values)

    keys: list[str] = []
    for value in values:
        for item in str(value).split(","):
            key = item.strip()
            if key and key not in keys:
                keys.append(key)
    return tuple(keys)


def load_dlubal_api_key(
    api_key: str | None,
    api_key_name: str,
    config_path: str | Path | None,
) -> str:
    direct_key = str(api_key or "").strip()
    if direct_key:
        return direct_key

    key_name = str(api_key_name or "default").strip() or "default"
    config_file = find_config_ini(config_path)
    if config_file is None:
        raise ValueError("Dlubal config.ini not found. Pass --api-key or --config-path.")

    config = configparser.ConfigParser()
    config.read(config_file, encoding="utf-8")
    if "api_keys" not in config:
        raise ValueError(f"config.ini at {config_file} must contain an [api_keys] section.")
    if key_name not in config["api_keys"]:
        raise ValueError(f"API key name '{key_name}' not found in {config_file}.")

    loaded_key = str(config["api_keys"][key_name] or "").strip()
    if not loaded_key:
        raise ValueError(f"API key name '{key_name}' is empty in {config_file}.")
    return loaded_key


def find_config_ini(config_path: str | Path | None) -> Path | None:
    candidates: list[Path] = []
    if config_path is not None:
        path = Path(config_path)
        candidates.append(path / "config.ini" if path.suffix.lower() != ".ini" else path)
        if not path.is_absolute():
            candidates.append(Path(sys.executable).parent / path / "config.ini")
            candidates.append(Path(__file__).parent / path / "config.ini")
            candidates.append(Path(__file__).parent.parent / path / "config.ini")

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidates.append(Path(local_app_data) / "Dlubal" / "api" / "config.ini")

    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def bool_from_env(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be a boolean value.")


def settings_from_env() -> RFEMServerSettings:
    raw_rate_limit = os.environ.get("RFEM_MCP_RATE_LIMIT_RPM")
    return RFEMServerSettings(
        api_key=os.environ.get("RFEM_API_KEY") or os.environ.get("API_KEY"),
        api_key_name=os.environ.get("RFEM_API_KEY_NAME")
        or os.environ.get("API_KEY_NAME")
        or "default",
        api_url=os.environ.get("RFEM_API_URL") or "localhost",
        config_path=os.environ.get("RFEM_CONFIG_PATH")
        or os.environ.get("CONFIG_INI_PATH")
        or "dlubal/api",
        rfem_exe=os.environ.get("RFEM_EXE_PATH") or DEFAULT_RFEM_EXE,
        host=os.environ.get("RFEM_MCP_HOST") or "127.0.0.1",
        port=int(os.environ.get("RFEM_MCP_PORT") or "8000"),
        transport=os.environ.get("RFEM_MCP_TRANSPORT") or "streamable-http",
        require_auth=bool_from_env("RFEM_MCP_REQUIRE_AUTH", False),
        allowed_client_keys=parse_client_keys(os.environ.get("RFEM_MCP_ALLOWED_CLIENT_KEYS")),
        rate_limit_rpm=int(raw_rate_limit) if raw_rate_limit else None,
        log_level=os.environ.get("RFEM_MCP_LOG_LEVEL") or "INFO",
        log_json=bool_from_env("RFEM_MCP_LOG_JSON", True),
        enable_script_tool=bool_from_env("RFEM_ENABLE_SCRIPT_TOOL", False),
    )
