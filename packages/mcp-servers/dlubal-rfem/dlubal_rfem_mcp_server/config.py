from __future__ import annotations

import os
from pathlib import Path

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def opendesign_data_dir() -> Path:
    base = Path(os.environ.get("APPDATA", Path.home() / ".opendesign"))
    return base / "OpenDesign"


def default_history_path() -> Path:
    return opendesign_data_dir() / "tool-history" / "recent.json"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DLUBAL_RFEM_",
        extra="ignore",
        frozen=True,
        populate_by_name=True,
    )

    api_key: SecretStr
    api_key_name: str = "default"
    api_url: str = "localhost"
    rfem_exe_path: Path = Field(
        default=Path(r"C:\Program Files\Dlubal\RFEM 6\bin\RFEM6.exe"),
        validation_alias="DLUBAL_RFEM_EXE_PATH",
    )
    history_path: Path = Field(
        default_factory=default_history_path,
        validation_alias="OPENDESIGN_TOOL_HISTORY_PATH",
    )
    history_limit: int = Field(default=100, ge=1, le=1000)

    @field_validator("api_key")
    @classmethod
    def reject_empty_api_key(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("DLUBAL_RFEM_API_KEY is empty")
        return value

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
            if any(error.get("loc") == ("api_key",) for error in exc.errors()):
                raise ValueError(
                    "RFEM API key is unavailable; set DLUBAL_RFEM_API_KEY "
                    f"in {env_file}"
                ) from exc
            raise ValueError(f"Invalid RFEM MCP configuration in {env_file}") from exc
