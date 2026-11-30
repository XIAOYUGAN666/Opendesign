from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from src.interfaces.api.app_factory import create_app
from src.infrastructure.config.settings import Settings
from src.modules.attachments.extraction import ExtractionService


@pytest.mark.parametrize("failure", [None, "startup", "cleanup"])
def test_application_closes_its_database_pool_even_when_lifecycle_fails(
    postgres_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure: str | None,
) -> None:
    config = Config(str(Path(__file__).resolve().parents[3] / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", postgres_url)
    command.upgrade(config, "head")
    app = create_app(
        Settings(
            _env_file=None,
            database_url=postgres_url,
            api_server_public_token="public-lifecycle-test",
            api_server_tauri_token="tauri-lifecycle-test",
            api_server_agent_token="agent-lifecycle-test",
            api_server_data_dir=str(tmp_path),
            api_server_allowed_origins="http://localhost:3000",
        )
    )
    owned_engine = app.state.session_factory.kw["bind"]
    owned_pool = owned_engine.pool
    backend_pid: int | None = None

    async def health_check() -> None:
        nonlocal backend_pid
        async with owned_engine.connect() as connection:
            backend_pid = await connection.scalar(text("SELECT pg_backend_pid()"))
        assert owned_pool.checkedin() == 1
        if failure == "startup":
            raise RuntimeError("injected startup failure")

    original_stop = ExtractionService.stop

    async def stop_then_fail(extraction: ExtractionService) -> None:
        await original_stop(extraction)
        raise RuntimeError("injected cleanup failure")

    app.state.database_health_check = health_check
    if failure == "cleanup":
        monkeypatch.setattr(ExtractionService, "stop", stop_then_fail)

    async def exercise_lifecycle() -> None:
        try:
            if failure is None:
                async with app.router.lifespan_context(app):
                    assert owned_pool.checkedin() >= 1
            else:
                with pytest.raises(RuntimeError, match=f"^api_server_{failure}_failed$"):
                    async with app.router.lifespan_context(app):
                        assert failure == "cleanup"
            assert owned_pool.checkedin() == 0
            assert owned_pool.checkedout() == 0
            observer = create_engine(postgres_url)
            try:
                with observer.connect() as connection:
                    assert (
                        connection.scalar(
                            text(
                                "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
                                "AND pid = :pid"
                            ),
                            {"pid": backend_pid},
                        )
                        == 0
                    )
            finally:
                observer.dispose()
        finally:
            # A failing RED must not leak its test-owned connection into later tests.
            await owned_engine.dispose()

    asyncio.run(exercise_lifecycle())
