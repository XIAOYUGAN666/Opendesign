from __future__ import annotations

import os
from collections.abc import Iterator
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text

from tests.support.postgres import SecretDatabaseUrl, build_ephemeral_database_url


def _test_admin_url() -> str:
    admin_url = os.environ.get("API_SERVER_TEST_ADMIN_URL")
    if admin_url is None:
        pytest.skip("API_SERVER_TEST_ADMIN_URL is required for PostgreSQL integration tests")
    return admin_url


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    admin_url = _test_admin_url()
    database_name = f"api_server_test_{uuid4().hex}"
    database_url = build_ephemeral_database_url(admin_url, database_name)
    engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{database_name}"'))
        yield SecretDatabaseUrl(database_url)
    finally:
        with engine.connect() as connection:
            connection.execute(
                text(
                    "SELECT pg_terminate_backend(pid) "
                    "FROM pg_stat_activity "
                    "WHERE datname = :database_name AND pid <> pg_backend_pid()"
                ),
                {"database_name": database_name},
            )
            connection.execute(text(f'DROP DATABASE IF EXISTS "{database_name}"'))
        engine.dispose()
