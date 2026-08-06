from __future__ import annotations

import os
import configparser
import glob
import re
import sys
from pathlib import Path

from pydantic import Field, SecretStr, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_RFEM_EXE_PATH = Path(r"C:\Program Files\Dlubal\RFEM 6\bin\RFEM6.exe")


def natural_version_key(value: str) -> tuple[tuple[int, object], ...]:
    return tuple(
        (1, int(part)) if part.isdigit() else (0, part.casefold())
        for part in re.split(r"(\d+)", value)
    )


def find_dlubal_exe(dir_prefix: str, exe_name: str, registry_key: str) -> Path | None:
    if sys.platform != "win32":
        return None

    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, rf"Software\Dlubal\{registry_key}"
        ) as key:
            app_path, _ = winreg.QueryValueEx(key, "ApplicationPath")
            if app_path and Path(app_path).exists():
                return Path(app_path)
    except Exception:
        pass

    for base in (r"C:\Program Files\Dlubal", r"C:\Program Files (x86)\Dlubal"):
        pattern = os.path.join(base, f"{dir_prefix}*", "bin", exe_name)
        matches = sorted(glob.glob(pattern), key=natural_version_key, reverse=True)
        if matches:
            return Path(matches[0])
    return None


def official_config_ini_candidates(rfem_exe_path: Path | None = None) -> list[Path]:
    candidates: list[Path] = []
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidates.append(Path(local_app_data) / "Dlubal" / "api" / "config.ini")

    if rfem_exe_path is not None:
        candidates.append(
            rfem_exe_path.parent
            / "Lib"
            / "site-packages"
            / "dlubal"
            / "api"
            / "config.ini"
        )
    return candidates


def load_api_key_from_ini(
    key_name: str = "default",
    rfem_exe_path: Path | None = None,
) -> str | None:
    candidates = official_config_ini_candidates(rfem_exe_path)

    for candidate in candidates:
        if candidate.exists():
            cfg = configparser.ConfigParser()
            cfg.read(candidate)
            if "api_keys" in cfg and key_name in cfg["api_keys"]:
                value = cfg["api_keys"][key_name].strip()
                return value or None
    return None


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DLUBAL_RFEM_",
        extra="ignore",
        frozen=True,
        populate_by_name=True,
    )

    api_key: SecretStr | None = None
    api_key_name: str = "default"
    api_url: str = "localhost"
    api_port: int = 9000
    rfem_exe_path: Path = Field(
        default=DEFAULT_RFEM_EXE_PATH,
        validation_alias="DLUBAL_RFEM_EXE_PATH",
    )

    @model_validator(mode="after")
    def resolve_official_fallbacks(self) -> "Settings":
        rfem_exe_path = self.rfem_exe_path
        if rfem_exe_path == DEFAULT_RFEM_EXE_PATH and not rfem_exe_path.exists():
            discovered = find_dlubal_exe("RFEM 6", "RFEM6.exe", "RFEM6")
            if discovered is not None:
                object.__setattr__(self, "rfem_exe_path", discovered)
                rfem_exe_path = discovered

        secret = self.api_key.get_secret_value() if self.api_key else ""
        if not secret.strip():
            fallback = load_api_key_from_ini(self.api_key_name, rfem_exe_path)
            if fallback and fallback.strip():
                object.__setattr__(self, "api_key", SecretStr(fallback.strip()))
            else:
                raise ValueError("DLUBAL_RFEM_API_KEY is unavailable")
        return self

    @property
    def required_api_key(self) -> str:
        if self.api_key is None:
            raise ValueError("DLUBAL_RFEM_API_KEY is unavailable")
        return self.api_key.get_secret_value()

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Settings":
        configured_path = path or os.environ.get("OPENDESIGN_ENV_FILE")
        if not configured_path:
            raise ValueError(
                "OpenDesign environment file not found: set OPENDESIGN_ENV_FILE"
            )

        env_file = Path(configured_path).expanduser().resolve()
        if not env_file.is_file():
            raise ValueError(f"OpenDesign environment file not found: {env_file}")

        try:
            return cls(_env_file=env_file, _env_file_encoding="utf-8")
        except ValidationError as exc:
            if any(
                error.get("loc") in {("api_key",), ()}
                for error in exc.errors()
            ):
                raise ValueError(
                    "RFEM API key is unavailable; set DLUBAL_RFEM_API_KEY "
                    f"in {env_file}"
                ) from exc
            raise ValueError(f"Invalid RFEM MCP configuration in {env_file}") from exc
