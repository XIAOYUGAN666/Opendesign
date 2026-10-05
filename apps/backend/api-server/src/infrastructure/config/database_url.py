from __future__ import annotations

from pathlib import Path

from dotenv import dotenv_values


def resolve_migration_database_url(
    *,
    explicit_url: str | None,
    environment_url: str | None,
    env_file: Path,
) -> str:
    """Resolve an Alembic URL without requiring callers to export local secrets."""
    for database_url in (explicit_url, environment_url):
        if database_url is not None and database_url.strip():
            return database_url

    file_database_url = dotenv_values(env_file).get("DATABASE_URL")
    if isinstance(file_database_url, str) and file_database_url.strip():
        return file_database_url

    raise RuntimeError("DATABASE_URL is required for migration commands")
