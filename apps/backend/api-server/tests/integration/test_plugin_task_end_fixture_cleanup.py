from __future__ import annotations

import logging
import os
import signal
import stat
import sys
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text

from tests.support import plugin_task_end_server as fixture
from tests.support.postgres import SecretDatabaseUrl


@pytest.mark.skipif(sys.platform != "win32", reason="Windows read-only file deletion semantics")
def test_readonly_ready_cleanup_preserves_error_but_drops_its_exact_database(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin_url = os.environ.get("API_SERVER_TEST_ADMIN_URL")
    if admin_url is None:
        pytest.skip("API_SERVER_TEST_ADMIN_URL is required for PostgreSQL integration tests")
    admin_url = fixture._maintenance_url()
    database_uuid = uuid4()
    database_name = f"api_server_test_{database_uuid.hex}"
    ready_file = tmp_path / "ready.json"
    admin_engines = []
    admin_pools = []

    def capture_admin_engine(*args, **kwargs):
        engine = create_engine(*args, **kwargs)
        admin_engines.append(engine)
        admin_pools.append(engine.pool)
        return engine

    class ReadonlyShutdown:
        def __iter__(self) -> Iterator[str]:
            # The real file exists and has closed before fixture starts reading stdin.
            ready_file.chmod(stat.S_IREAD)
            yield '{"command":"shutdown"}\n'

    monkeypatch.setattr(fixture, "create_engine", capture_admin_engine)
    monkeypatch.setattr(fixture, "uuid4", lambda: database_uuid)
    monkeypatch.setattr(sys, "stdin", ReadonlyShutdown())
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "plugin_task_end_server",
            "--ready-file",
            str(ready_file),
            "--thread-id",
            str(uuid4()),
            "--logical-run-id",
            str(uuid4()),
            "--interrupt-id",
            "readonly-ready-cleanup",
        ],
    )
    previous_logging_disable = logging.root.manager.disable
    previous_sigterm = signal.getsignal(signal.SIGTERM)
    observer = create_engine(SecretDatabaseUrl(admin_url), isolation_level="AUTOCOMMIT")
    try:
        with observer.connect() as connection:
            assert (
                connection.scalar(
                    text("SELECT count(*) FROM pg_database WHERE datname = :name"),
                    {"name": database_name},
                )
                == 0
            )
        with pytest.raises(PermissionError):
            fixture.main()
        assert ready_file.exists()
        assert not (ready_file.stat().st_mode & stat.S_IWRITE)
        with observer.connect() as connection:
            assert (
                connection.scalar(
                    text("SELECT count(*) FROM pg_database WHERE datname = :name"),
                    {"name": database_name},
                )
                == 0
            )
        assert len(admin_pools) == 1
        assert admin_pools[0].checkedin() == 0
        assert admin_pools[0].checkedout() == 0
    finally:
        logging.disable(previous_logging_disable)
        signal.signal(signal.SIGTERM, previous_sigterm)
        if ready_file.exists():
            ready_file.chmod(stat.S_IWRITE)
            ready_file.unlink()
        # The RED itself must clean its own exact UUID database and pooled admin connection.
        with observer.connect() as connection:
            connection.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = :name AND pid <> pg_backend_pid()"
                ),
                {"name": database_name},
            )
            connection.execute(text(f'DROP DATABASE IF EXISTS "{database_name}"'))
        observer.dispose()
        for engine in admin_engines:
            engine.dispose()
