from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import SecretStr

from dlubal_rfem_mcp_server.config import Settings
from dlubal_rfem_mcp_server.lifecycle import health_check, start_rfem
from dlubal_rfem_mcp_server.session import RfemSession


class FakeApplication:
    def __init__(self) -> None:
        self.healthy = True
        self.health_calls = 0

    def get_application_info(self) -> dict[str, str]:
        self.health_calls += 1
        if not self.healthy:
            raise ConnectionError("disconnected")
        return {"name": "RFEM"}


def make_settings(exe_path: Path) -> Settings:
    return Settings(
        api_key=SecretStr("secret"),
        api_key_name="default",
        api_url="localhost",
        rfem_exe_path=exe_path,
    )


def test_session_connects_lazily_and_reuses_healthy_application() -> None:
    created: list[FakeApplication] = []

    def factory(**_: Any) -> FakeApplication:
        app = FakeApplication()
        created.append(app)
        return app

    session = RfemSession("default", "secret", "localhost", factory)

    first = session.get_active_app()
    second = session.get_active_app()

    assert first is second
    assert len(created) == 1
    assert first.health_calls == 1


def test_session_reconnects_once_after_connection_is_lost() -> None:
    created: list[FakeApplication] = []

    def factory(**_: Any) -> FakeApplication:
        app = FakeApplication()
        created.append(app)
        return app

    session = RfemSession("default", "secret", "localhost", factory)
    first = session.get_active_app()
    first.healthy = False

    second = session.get_active_app()

    assert second is not first
    assert len(created) == 2


def test_session_serializes_initial_connection() -> None:
    created: list[FakeApplication] = []

    def factory(**_: Any) -> FakeApplication:
        app = FakeApplication()
        created.append(app)
        return app

    session = RfemSession("default", "secret", "localhost", factory)

    with ThreadPoolExecutor(max_workers=8) as executor:
        applications = list(executor.map(lambda _: session.get_active_app(), range(20)))

    assert len(created) == 1
    assert all(app is applications[0] for app in applications)


def test_start_rfem_is_idempotent_when_api_is_connected(tmp_path: Path) -> None:
    exe_path = tmp_path / "RFEM6.exe"
    exe_path.write_text("", encoding="utf-8")
    session = SimpleNamespace(is_connected=True)
    launches: list[Path] = []

    result = start_rfem(
        make_settings(exe_path),
        session,
        process_checker=lambda: True,
        process_launcher=launches.append,
        sleep=lambda _: None,
    )

    assert result["status"] == "running"
    assert result["started"] is False
    assert launches == []


def test_start_rfem_launches_and_waits_for_api(tmp_path: Path) -> None:
    exe_path = tmp_path / "RFEM6.exe"
    exe_path.write_text("", encoding="utf-8")
    attempts = iter([ConnectionError("loading"), object()])
    session = SimpleNamespace(
        is_connected=False,
        get_active_app=lambda: (
            (_ for _ in ()).throw(value) if isinstance(value := next(attempts), Exception) else value
        ),
    )
    launches: list[Path] = []

    result = start_rfem(
        make_settings(exe_path),
        session,
        process_checker=lambda: False,
        process_launcher=launches.append,
        sleep=lambda _: None,
        attempts=2,
        interval_seconds=0,
    )

    assert result == {"status": "running", "started": True, "apiConnected": True}
    assert launches == [exe_path]


def test_start_rfem_rejects_missing_executable(tmp_path: Path) -> None:
    settings = make_settings(tmp_path / "missing" / "RFEM6.exe")
    session = SimpleNamespace(is_connected=False)

    with pytest.raises(FileNotFoundError, match="DLUBAL_RFEM_EXE_PATH"):
        start_rfem(
            settings,
            session,
            process_checker=lambda: False,
            process_launcher=lambda _: None,
            sleep=lambda _: None,
        )


def test_start_rfem_times_out_when_api_never_connects(tmp_path: Path) -> None:
    exe_path = tmp_path / "RFEM6.exe"
    exe_path.write_text("", encoding="utf-8")
    session = SimpleNamespace(
        is_connected=False,
        get_active_app=lambda: (_ for _ in ()).throw(ConnectionError("loading")),
    )

    with pytest.raises(TimeoutError, match="API did not become reachable"):
        start_rfem(
            make_settings(exe_path),
            session,
            process_checker=lambda: True,
            process_launcher=lambda _: None,
            sleep=lambda _: None,
            attempts=2,
            interval_seconds=0,
        )


def test_health_check_returns_safe_runtime_metadata() -> None:
    result = health_check(
        SimpleNamespace(is_connected=True),
        server_version="0.2.0",
        available_tools=["tool.a", "tool.b"],
        process_checker=lambda: True,
    )

    assert result == {
        "serverVersion": "0.2.0",
        "rfemProcessRunning": True,
        "rfemApiConnected": True,
        "availableTools": ["tool.a", "tool.b"],
    }
