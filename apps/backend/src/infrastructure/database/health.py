from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine

from src.infrastructure.config.settings import Settings
from src.modules.common.exceptions import ApiDatabaseUnavailable


def _migration_head() -> str | None:
    workspace_root = Path(__file__).resolve().parents[3]
    return ScriptDirectory.from_config(
        Config(str(workspace_root / "alembic.ini"))
    ).get_current_head()


async def verify_database_health(settings: Settings) -> None:
    engine = create_async_engine(settings.database_url_value, pool_pre_ping=True)
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
            current_revision = await connection.scalar(
                text("SELECT version_num FROM alembic_version")
            )
    except SQLAlchemyError as exc:
        raise ApiDatabaseUnavailable() from exc
    finally:
        await engine.dispose()

    if current_revision != _migration_head():
        raise ApiDatabaseUnavailable()
