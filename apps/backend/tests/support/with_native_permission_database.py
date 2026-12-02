from __future__ import annotations

import os
import subprocess
import sys
from contextlib import contextmanager
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


@contextmanager
def owned_database():
    admin_url = make_url(os.environ["API_SERVER_TEST_ADMIN_URL"])
    if admin_url.host != "127.0.0.1" or admin_url.database != "postgres":
        raise RuntimeError("A local PostgreSQL maintenance database is required")
    name = f"api_server_test_{uuid4().hex}"
    engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        url = admin_url.set(database=name).render_as_string(hide_password=False)
        config = Config("alembic.ini")
        config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
        command.upgrade(config, "head")
        yield url
    finally:
        with engine.connect() as conn:
            conn.execute(
                text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = :name"),
                {"name": name},
            )
            conn.execute(text(f'DROP DATABASE "{name}"'))
        engine.dispose()


if __name__ == "__main__":
    with owned_database() as database:
        args = sys.argv[1:]
        result = subprocess.run(args, env={**os.environ, "API_SERVER_TEST_DATABASE_URL": database}, check=False)
    raise SystemExit(result.returncode)
