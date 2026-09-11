from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from secrets import compare_digest
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def resolve_api_server_data_dir(value: str | None) -> Path:
    if value is None or not value.strip():
        raise ValueError("api server data storage is unavailable")
    try:
        resolved = Path(value).resolve(strict=True)
    except OSError as error:
        raise ValueError("api server data storage is unavailable") from error
    if not resolved.is_dir():
        raise ValueError("api server data storage is unavailable")
    return resolved


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="forbid", enable_decoding=False)

    database_url: SecretStr
    api_server_public_token: SecretStr
    api_server_tauri_token: SecretStr
    api_server_agent_token: SecretStr
    api_server_data_dir: str | None = None
    api_server_workspace_intent_ttl_seconds: int = Field(default=300, ge=1, le=3600)
    api_server_environment: Literal["development", "production"] = "development"
    api_server_allowed_origins: tuple[str, ...]
    api_server_allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost", "testserver")

    @field_validator("database_url")
    @classmethod
    def database_must_be_loopback_postgresql(cls, value: SecretStr | str) -> SecretStr | str:
        database_url = value.get_secret_value() if isinstance(value, SecretStr) else value
        parsed = urlsplit(database_url)
        if (
            parsed.scheme != "postgresql+psycopg"
            or parsed.hostname != "127.0.0.1"
            or not parsed.path.strip("/")
        ):
            raise ValueError("database_url must use loopback PostgreSQL")
        return value

    @field_validator("api_server_allowed_origins", "api_server_allowed_hosts", mode="before")
    @classmethod
    def parse_comma_separated_values(cls, value: object) -> tuple[str, ...]:
        if isinstance(value, str):
            values = tuple(item.strip() for item in value.split(",") if item.strip())
        elif isinstance(value, (list, tuple)) and all(isinstance(item, str) for item in value):
            values = tuple(item.strip() for item in value if item.strip())
        else:
            raise ValueError("must be a comma-separated string or sequence of strings")
        if not values or "*" in values:
            raise ValueError("must contain explicit values and cannot contain a wildcard")
        return values

    @model_validator(mode="after")
    def principals_must_differ(self) -> Settings:
        tokens = (
            self.api_server_public_token.get_secret_value(),
            self.api_server_tauri_token.get_secret_value(),
            self.api_server_agent_token.get_secret_value(),
        )
        if any(
            compare_digest(left, right)
            for index, left in enumerate(tokens)
            for right in tokens[index + 1 :]
        ):
            raise ValueError("public and Tauri principals must differ")
        return self

    @property
    def allowed_origins(self) -> tuple[str, ...]:
        return self.api_server_allowed_origins

    @property
    def database_url_value(self) -> str:
        return self.database_url.get_secret_value()


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # Required values are loaded from the project .env.
