from __future__ import annotations

import pytest

from tests.support.postgres import SecretDatabaseUrl, build_ephemeral_database_url


def test_ephemeral_database_url_keeps_the_server_and_replaces_the_database() -> None:
    url = build_ephemeral_database_url(
        "postgresql+psycopg://tester:example-password@127.0.0.1:5432/postgres",
        "api_server_test_4f1e2d3c",
    )

    assert url == (
        "postgresql+psycopg://tester:example-password@127.0.0.1:5432/api_server_test_4f1e2d3c"
    )


def test_ephemeral_database_url_refuses_a_non_maintenance_database() -> None:
    with pytest.raises(ValueError, match="maintenance database"):
        build_ephemeral_database_url(
            "postgresql+psycopg://tester:example-password@127.0.0.1:5432/opendesign",
            "api_server_test_4f1e2d3c",
        )


def test_database_url_keeps_its_value_but_redacts_its_representation() -> None:
    url = SecretDatabaseUrl(
        "postgresql+psycopg://tester:example-password@127.0.0.1:5432/api_server_test_4f1e2d3c"
    )

    assert str(url).endswith("/api_server_test_4f1e2d3c")
    assert "example-password" not in repr(url)
