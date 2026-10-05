from __future__ import annotations

from pathlib import Path

from src.infrastructure.config.database_url import resolve_migration_database_url


def test_explicit_alembic_url_has_priority_over_environment_and_env_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("DATABASE_URL=postgresql+psycopg://file-host/file-db\n", encoding="utf-8")

    database_url = resolve_migration_database_url(
        explicit_url="postgresql+psycopg://explicit-host/explicit-db",
        environment_url="postgresql+psycopg://environment-host/environment-db",
        env_file=env_file,
    )

    assert database_url == "postgresql+psycopg://explicit-host/explicit-db"


def test_environment_url_has_priority_over_workspace_env_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("DATABASE_URL=postgresql+psycopg://file-host/file-db\n", encoding="utf-8")

    database_url = resolve_migration_database_url(
        explicit_url=None,
        environment_url="postgresql+psycopg://environment-host/environment-db",
        env_file=env_file,
    )

    assert database_url == "postgresql+psycopg://environment-host/environment-db"


def test_workspace_env_file_supplies_database_url_when_no_override_exists(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("DATABASE_URL=postgresql+psycopg://file-host/file-db\n", encoding="utf-8")

    database_url = resolve_migration_database_url(
        explicit_url=None,
        environment_url=None,
        env_file=env_file,
    )

    assert database_url == "postgresql+psycopg://file-host/file-db"


def test_raises_when_no_database_url_source_is_configured(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"

    try:
        resolve_migration_database_url(
            explicit_url=None,
            environment_url=None,
            env_file=env_file,
        )
    except RuntimeError as error:
        assert str(error) == "DATABASE_URL is required for migration commands"
    else:
        raise AssertionError("expected a missing DATABASE_URL error")
