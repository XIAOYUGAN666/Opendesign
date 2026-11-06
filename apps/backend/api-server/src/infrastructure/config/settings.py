from __future__ import annotations

import os
from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from secrets import compare_digest
from typing import Any, Literal
from urllib.parse import urlsplit

from dotenv import dotenv_values
from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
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
    model_config = SettingsConfigDict(
        env_file=(
            Path(__file__).resolve().parents[3] / ".env",
            Path(__file__).resolve().parents[3] / ".env.bailian.local",
        ),
        extra="forbid",
        enable_decoding=False,
    )

    def __init__(self, **values: Any) -> None:
        files = values.get("_env_file", self.model_config.get("env_file"))
        explicit = "dashscope_api_key" in values or any(
            name.casefold() == "dashscope_api_key" for name in os.environ
        )
        if not explicit and isinstance(files, (tuple, list)) and len(files) == 2:

            def secret(path: Path | str) -> str | None:
                entries = dotenv_values(path)
                return next(
                    (
                        value
                        for name, value in reversed(entries.items())
                        if name.casefold() == "dashscope_api_key"
                    ),
                    None,
                )

            first, second = secret(files[0]), secret(files[1])
            if first and first.strip() and second and second.strip() and first != second:
                raise ValueError("conflicting private dotenv configuration")
        super().__init__(**values)

    database_url: SecretStr
    api_server_public_token: SecretStr
    api_server_tauri_token: SecretStr
    api_server_agent_token: SecretStr
    api_server_data_dir: str | None = None
    api_server_workspace_intent_ttl_seconds: int = Field(default=300, ge=1, le=3600)
    attachment_max_files_per_message: int = Field(default=10, ge=1, le=100)
    attachment_max_file_bytes: int = Field(default=50 * 1024 * 1024, ge=1)
    attachment_max_message_bytes: int = Field(default=100 * 1024 * 1024, ge=1)
    attachment_unsealed_ttl_seconds: int = Field(default=86400, ge=1)
    attachment_extraction_concurrency: int = Field(default=1, ge=1, le=4)
    attachment_extraction_timeout_seconds: int = Field(default=60, ge=1, le=300)
    api_server_environment: Literal["development", "production"] = "development"
    api_server_allowed_origins: tuple[str, ...]
    api_server_allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost", "testserver")
    dashscope_api_key: SecretStr | None = None
    knowledge_bailian_workspace_id: Literal["ws-sxgonkqqich0792u"] = "ws-sxgonkqqich0792u"
    knowledge_bailian_region: Literal["cn-beijing"] = "cn-beijing"
    mineru_token: SecretStr | None = None
    knowledge_mineru_proxy_url: SecretStr | None = None
    knowledge_mineru_cdn_addresses: tuple[str, ...] = ()
    openai_api_key: SecretStr | None = None
    openrouter_api_key: SecretStr | None = None
    qdrant_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:6333")
    qdrant_api_key: SecretStr | None = None
    knowledge_max_source_bytes: int = Field(default=2_147_483_648, ge=1)
    knowledge_worker_concurrency: int = Field(default=2, ge=1, le=8)
    knowledge_mineru_concurrency: int = Field(default=2, ge=1, le=8)
    knowledge_openai_concurrency: int = Field(default=4, ge=1, le=16)
    knowledge_openrouter_concurrency: int = Field(default=1, ge=1, le=8)
    knowledge_qdrant_write_concurrency: int = Field(default=2, ge=1, le=8)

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

    @field_validator(
        "dashscope_api_key",
        "mineru_token",
        "openai_api_key",
        "openrouter_api_key",
        "qdrant_api_key",
        "knowledge_mineru_proxy_url",
        mode="before",
    )
    @classmethod
    def empty_knowledge_secret_is_absent(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("knowledge_mineru_proxy_url")
    @classmethod
    def mineru_proxy_must_be_loopback_http(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        parsed = urlsplit(value.get_secret_value())
        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
            or parsed.port is None
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("MinerU proxy must be an unambiguous loopback HTTP origin")
        return value

    @field_validator("knowledge_mineru_cdn_addresses", mode="before")
    @classmethod
    def parse_mineru_cdn_addresses(cls, value: object) -> tuple[str, ...]:
        if value is None or value == "" or value == () or value == []:
            return ()
        if isinstance(value, str):
            addresses = tuple(item.strip() for item in value.split(",") if item.strip())
        elif isinstance(value, (list, tuple)) and all(isinstance(item, str) for item in value):
            addresses = tuple(item.strip() for item in value if item.strip())
        else:
            raise ValueError("MinerU CDN addresses must be IP literals")
        if not addresses or len(addresses) > 8 or len(set(addresses)) != len(addresses):
            raise ValueError("MinerU CDN addresses must be one to eight unique public IP literals")
        try:
            parsed = tuple(ip_address(item) for item in addresses)
        except ValueError:
            raise ValueError("MinerU CDN addresses must be IP literals") from None
        if any(not address.is_global for address in parsed):
            raise ValueError("MinerU CDN addresses must be public IP literals")
        return addresses

    @field_validator("qdrant_url")
    @classmethod
    def qdrant_must_be_loopback_http(cls, value: AnyHttpUrl) -> AnyHttpUrl:
        if (
            value.scheme != "http"
            or value.host not in {"127.0.0.1", "localhost", "[::1]"}
            or value.username is not None
            or value.password is not None
            or value.path not in {None, "", "/"}
            or value.query is not None
            or value.fragment is not None
        ):
            raise ValueError("Qdrant URL must be an unambiguous loopback HTTP origin")
        return value

    @property
    def knowledge_bailian_configured(self) -> bool:
        return bool(self.dashscope_api_key)

    @property
    def knowledge_ingestion_configured(self) -> bool:
        return all((self.mineru_token, self.openai_api_key, self.openrouter_api_key))

    @property
    def allowed_origins(self) -> tuple[str, ...]:
        return self.api_server_allowed_origins

    @property
    def database_url_value(self) -> str:
        return self.database_url.get_secret_value()


@lru_cache
def get_settings() -> Settings:
    return Settings()  # Required values are loaded from the workspace .env.
