from __future__ import annotations

import os
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

from src.infrastructure.config.database_url import resolve_migration_database_url
from src.infrastructure.database.base import Base
from src.modules.attachments import models as attachment_models
from src.modules.knowledge import models as knowledge_models
from src.modules.workspaces import models as workspace_models

del attachment_models, knowledge_models, workspace_models
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

database_url = resolve_migration_database_url(
    explicit_url=config.get_main_option("sqlalchemy.url"),
    environment_url=os.environ.get("DATABASE_URL"),
    env_file=Path(__file__).resolve().parents[1] / ".env.api",
)
config.set_main_option("sqlalchemy.url", database_url)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
