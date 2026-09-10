from __future__ import annotations

import re

from sqlalchemy.engine import make_url

_EPHEMERAL_DATABASE_NAME = re.compile(r"api_server_test_[0-9a-f]{8,32}")
_MAINTENANCE_DATABASES = frozenset({"postgres", "template1"})


class SecretDatabaseUrl(str):
    """A usable SQLAlchemy URL that does not reveal credentials in test failures."""

    def __repr__(self) -> str:
        return "'<redacted PostgreSQL database URL>'"


def build_ephemeral_database_url(admin_url: str, database_name: str) -> str:
    """Return a sibling database URL without allowing a test to target app data."""
    parsed = make_url(admin_url)
    if parsed.get_backend_name() != "postgresql":
        raise ValueError("test database admin URL must use PostgreSQL")
    if parsed.database not in _MAINTENANCE_DATABASES:
        raise ValueError("test database admin URL must target a maintenance database")
    if not _EPHEMERAL_DATABASE_NAME.fullmatch(database_name):
        raise ValueError("test database name must be an api_server_test_ UUID name")
    return parsed.set(database=database_name).render_as_string(hide_password=False)
