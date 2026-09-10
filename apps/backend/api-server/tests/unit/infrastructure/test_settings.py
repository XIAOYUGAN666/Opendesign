from __future__ import annotations

import asyncio
import os

import pytest
from pydantic import ValidationError

from src.infrastructure.app_factory import (
    configure_windows_asyncio_policy,
    uvicorn_selector_event_loop_factory,
)
from src.infrastructure.config.settings import Settings


def make_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "database_url": "postgresql+psycopg://api_server:dev-only@127.0.0.1:55432/api_server",
        "api_server_public_token": "public-token-for-unit-tests",
        "api_server_tauri_token": "tauri-token-for-unit-tests",
        "api_server_agent_token": "agent-token-for-unit-tests",
        "api_server_allowed_origins": "http://localhost:3000,http://tauri.localhost,tauri://localhost",
        "api_server_environment": "development",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_settings_reject_missing_or_equal_principals() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None)

    with pytest.raises(ValidationError, match="must differ"):
        make_settings(api_server_tauri_token="public-token-for-unit-tests")


def test_settings_redacts_principals_and_parses_explicit_origins() -> None:
    settings = make_settings()

    assert "public-token-for-unit-tests" not in repr(settings)
    assert "tauri-token-for-unit-tests" not in repr(settings)
    assert "agent-token-for-unit-tests" not in repr(settings)
    assert settings.allowed_origins == (
        "http://localhost:3000",
        "http://tauri.localhost",
        "tauri://localhost",
    )


def test_settings_redacts_database_credentials() -> None:
    settings = make_settings(
        database_url="postgresql+psycopg://api_server:example-password@127.0.0.1:5432/opendesign"
    )

    assert "example-password" not in repr(settings)


@pytest.mark.skipif(os.name != "nt", reason="Psycopg's loop restriction is Windows-specific")
def test_windows_runtime_uses_selector_event_loop_for_psycopg() -> None:
    configure_windows_asyncio_policy()

    assert isinstance(asyncio.get_event_loop_policy(), asyncio.WindowsSelectorEventLoopPolicy)


def test_uvicorn_uses_the_selector_loop_factory_for_psycopg() -> None:
    loop = uvicorn_selector_event_loop_factory()
    try:
        assert isinstance(loop, asyncio.SelectorEventLoop)
    finally:
        loop.close()


@pytest.mark.parametrize(
    "database_url",
    [
        "sqlite+aiosqlite:///api_server.db",
        "postgresql+psycopg://api_server:dev-only@localhost:55432/api_server",
        "postgresql+psycopg://api_server:dev-only@example.com:55432/api_server",
    ],
)
def test_settings_reject_non_loopback_postgresql(database_url: str) -> None:
    with pytest.raises(ValidationError, match="loopback PostgreSQL"):
        make_settings(database_url=database_url)


def test_settings_rejects_equal_agent_principal() -> None:
    with pytest.raises(ValidationError, match="must differ"):
        make_settings(api_server_agent_token="public-token-for-unit-tests")

    with pytest.raises(ValidationError, match="must differ"):
        make_settings(api_server_agent_token="tauri-token-for-unit-tests")
