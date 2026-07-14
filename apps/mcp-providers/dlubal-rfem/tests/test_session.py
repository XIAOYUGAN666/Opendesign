from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest

from dlubal_rfem_mcp.lifecycle import ProviderHealthProbe
from dlubal_rfem_mcp.script_runner import ExecutionGate
from dlubal_rfem_mcp.session import RfemSession


class FakeApplication:
    def __init__(self) -> None:
        self.healthy = True
        self.health_calls = 0
        self.close_calls = 0

    def get_application_info(self) -> dict[str, str]:
        self.health_calls += 1
        if not self.healthy:
            raise ConnectionError("disconnected")
        return {"name": "RFEM"}

    def close_connection(self) -> None:
        self.close_calls += 1


def test_session_opens_and_closes_a_fresh_connection_per_call() -> None:
    created: list[FakeApplication] = []

    def factory(**_: Any) -> FakeApplication:
        app = FakeApplication()
        created.append(app)
        return app

    session = RfemSession("default", "secret", "localhost", 9000, factory)

    with session.connection() as first:
        assert first is created[0]

    with session.connection() as second:
        assert second is created[1]

    assert first is not second
    assert len(created) == 2
    assert first.close_calls == 1
    assert second.close_calls == 1


def test_session_retries_connection_creation_before_failing() -> None:
    attempts = 0

    def factory(**_: Any) -> FakeApplication:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise ConnectionError("RFEM loading")
        return FakeApplication()

    session = RfemSession("default", "secret", "localhost", 9000, factory)

    with session.connection() as app:
        assert isinstance(app, FakeApplication)

    assert attempts == 3


def test_session_is_connected_closes_probe_connection() -> None:
    created: list[FakeApplication] = []

    def factory(**_: Any) -> FakeApplication:
        app = FakeApplication()
        created.append(app)
        return app

    session = RfemSession("default", "secret", "localhost", 9000, factory)

    assert session.is_connected() is True

    assert len(created) == 1
    assert created[0].health_calls == 1
    assert created[0].close_calls == 1


def test_session_serializes_rfem_connections() -> None:
    created: list[FakeApplication] = []

    def factory(**_: Any) -> FakeApplication:
        app = FakeApplication()
        created.append(app)
        return app

    session = RfemSession("default", "secret", "localhost", 9000, factory)

    with ThreadPoolExecutor(max_workers=8) as executor:
        applications = list(
            executor.map(lambda _: use_connection(session), range(20))
        )

    assert len(created) == 20
    assert applications == created
    assert all(app.close_calls == 1 for app in applications)


def test_session_passes_rfem_endpoint_to_application_factory() -> None:
    calls: list[dict[str, Any]] = []

    def factory(**kwargs: Any) -> FakeApplication:
        calls.append(kwargs)
        return FakeApplication()

    session = RfemSession("desktop", "secret", "127.0.0.1", 9100, factory)

    with session.connection():
        pass

    assert calls == [
        {
            "api_key_name": "desktop",
            "api_key_value": "secret",
            "url": "127.0.0.1",
            "port": 9100,
        }
    ]


def test_close_failure_becomes_warning_without_overwriting_success() -> None:
    class CloseFails(FakeApplication):
        def close_connection(self) -> None:
            self.close_calls += 1
            raise RuntimeError("close failed")

    app = CloseFails()
    session = RfemSession(
        "default",
        "secret",
        application_factory=lambda **kwargs: app,
    )
    warnings: list[str] = []

    with session.connection(cleanup_warnings=warnings) as active:
        assert active is app

    assert app.close_calls == 1
    assert warnings == ["connectionCleanupFailed"]


def test_user_code_is_never_retried_by_session() -> None:
    factory_calls = 0

    def factory(**kwargs: Any) -> FakeApplication:
        nonlocal factory_calls
        del kwargs
        factory_calls += 1
        return FakeApplication()

    session = RfemSession("default", "secret", application_factory=factory)

    with pytest.raises(ValueError, match="user failure"):
        with session.connection():
            raise ValueError("user failure")

    assert factory_calls == 1


def use_connection(session: RfemSession) -> FakeApplication:
    with session.connection() as app:
        return app


def failing_settings_loader():
    raise ValueError("unconfigured")


@pytest.mark.parametrize(
    (
        "configured",
        "installed",
        "running",
        "connected",
        "gate_status",
        "api_status",
        "execution_status",
    ),
    [
        (False, False, False, False, "idle", "unconfigured", "idle"),
        (True, True, False, False, "idle", "disconnected", "idle"),
        (True, True, True, True, "idle", "connected", "idle"),
        (True, True, True, False, "busy", "busy", "busy"),
        (True, True, True, False, "faulted", "disconnected", "faulted"),
    ],
)
def test_health_status_matrix(
    configured: bool,
    installed: bool,
    running: bool,
    connected: bool,
    gate_status: str,
    api_status: str,
    execution_status: str,
) -> None:
    gate = ExecutionGate()
    if gate_status == "busy":
        assert gate.try_enter() is True
    elif gate_status == "faulted":
        gate.mark_faulted()

    probe = ProviderHealthProbe(
        gate=gate,
        settings_loader=(lambda: object()) if configured else failing_settings_loader,
        installation_checker=lambda: installed,
        process_checker=lambda: running,
        connection_checker=lambda settings: connected,
    )

    result = probe.snapshot(
        declared_tools=("health_check", "run_rfem_script", "inspect_rfem_api"),
        visible_tools=("health_check", "inspect_rfem_api"),
    )

    assert result.api_status == api_status
    assert result.execution_status == execution_status
    assert result.model_dump(by_alias=True)["configured"] is configured
    assert result.model_dump(by_alias=True)["rfemInstalled"] is installed
    assert result.model_dump(by_alias=True)["rfemProcessRunning"] is running
    assert "apiKey" not in result.model_dump_json(by_alias=True)
    assert "executable" not in result.model_dump_json(by_alias=True).lower()


def test_busy_health_does_not_open_an_additional_probe_connection() -> None:
    gate = ExecutionGate()
    assert gate.try_enter() is True
    connection_calls = 0

    def connection_checker(settings: object) -> bool:
        nonlocal connection_calls
        del settings
        connection_calls += 1
        return True

    probe = ProviderHealthProbe(
        gate=gate,
        settings_loader=object,
        installation_checker=lambda: True,
        process_checker=lambda: True,
        connection_checker=connection_checker,
    )

    assert probe.snapshot(declared_tools=(), visible_tools=()).api_status == "busy"
    assert connection_calls == 0
