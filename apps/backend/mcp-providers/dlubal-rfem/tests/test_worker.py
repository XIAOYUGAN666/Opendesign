from __future__ import annotations

import os
from contextlib import contextmanager
from types import SimpleNamespace

from dlubal_rfem_mcp.script_runner import (
    SCRIPT_STDOUT_LIMIT,
    WorkerRequest,
    WorkerSuccessPayload,
)
from dlubal_rfem_mcp.worker import BoundedTextBuffer, execute_request, main


class FakeGeneralSettings:
    GLOBAL_AXES_ORIENTATION_ZUP = "ZUP"

    def __init__(self, orientation: str) -> None:
        self.global_axes_orientation = orientation


class FakeApp:
    def __init__(self, orientation: str = "ZUP", *, fail_orientation: bool = False) -> None:
        self.orientation = orientation
        self.fail_orientation = fail_orientation
        self.user_code_calls = 0

    def get_base_data(self):
        if self.fail_orientation:
            raise RuntimeError("base data unavailable")
        return SimpleNamespace(general_settings=FakeGeneralSettings(self.orientation))

    def mark_user_code(self) -> None:
        self.user_code_calls += 1


class FakeRfem:
    class BaseData:
        GeneralSettings = FakeGeneralSettings


def session_for(app: FakeApp, warnings: list[str] | None = None):
    @contextmanager
    def connection(*, cleanup_warnings):
        yield app
        if warnings:
            cleanup_warnings.extend(warnings)

    return SimpleNamespace(connection=connection)


def test_worker_exposes_official_orientation_helpers() -> None:
    app = FakeApp("ZUP")
    response = execute_request(
        WorkerRequest(code="print(z_up, gravity_sign, z(3)); app.mark_user_code()"),
        session=session_for(app),
        rfem_module=FakeRfem,
        common_module=SimpleNamespace(),
    )

    assert response.status == "completed"
    assert response.orientation == "zUp"
    assert response.stdout == "[Z-axis: UP, gravity_sign=-1]\nTrue -1 3\n"
    assert app.user_code_calls == 1


def test_refresh_orientation_updates_helpers_and_result_orientation() -> None:
    app = FakeApp("ZUP")
    response = execute_request(
        WorkerRequest(
            code=(
                "app.orientation = 'DOWN'; refresh_orientation(); "
                "print(z_up, gravity_sign, z(3))"
            )
        ),
        session=session_for(app),
        rfem_module=FakeRfem,
        common_module=SimpleNamespace(),
    )

    assert response.status == "completed"
    assert response.orientation == "zDown"
    assert "False 1 -3" in response.stdout


def test_refresh_orientation_failure_is_user_script_error_not_z_down() -> None:
    app = FakeApp("ZUP")
    response = execute_request(
        WorkerRequest(code="app.fail_orientation = True; refresh_orientation()"),
        session=session_for(app),
        rfem_module=FakeRfem,
        common_module=SimpleNamespace(),
    )

    assert response.status == "error"
    assert response.code == "UserScriptError"
    assert "base data unavailable" in response.message


def test_orientation_failure_prevents_user_code() -> None:
    app = FakeApp(fail_orientation=True)
    response = execute_request(
        WorkerRequest(code="app.mark_user_code()"),
        session=session_for(app),
        rfem_module=FakeRfem,
        common_module=SimpleNamespace(),
    )

    assert response.status == "error"
    assert response.code == "OrientationUnavailable"
    assert app.user_code_calls == 0


def test_cleanup_failure_is_stable_success_warning() -> None:
    response = execute_request(
        WorkerRequest(code="print('done')"),
        session=session_for(FakeApp(), ["connectionCleanupFailed"]),
        rfem_module=FakeRfem,
        common_module=SimpleNamespace(),
    )

    assert response.status == "completed"
    assert response.warnings == ["connectionCleanupFailed"]


def test_user_error_redacts_provider_sensitive_values() -> None:
    api_key = "api-secret"
    env_file = "C:/private/provider.env"
    command = "python -m dlubal_rfem_mcp.worker"
    response = execute_request(
        WorkerRequest(
            code=(
                "raise RuntimeError('api-secret C:/private/provider.env "
                "python -m dlubal_rfem_mcp.worker')"
            )
        ),
        session=session_for(FakeApp()),
        rfem_module=FakeRfem,
        common_module=SimpleNamespace(),
        sensitive_values=(api_key, env_file, command),
    )

    assert response.status == "error"
    assert response.code == "UserScriptError"
    assert "api-secret" not in response.message
    assert "C:/private/provider.env" not in response.message
    assert "python -m dlubal_rfem_mcp.worker" not in response.message
    assert response.message.count("[REDACTED]") == 3


def test_bounded_text_buffer_limits_utf8_bytes_at_write_time() -> None:
    capture = BoundedTextBuffer(SCRIPT_STDOUT_LIMIT)

    capture.write("鱼" * SCRIPT_STDOUT_LIMIT)

    assert len(capture.getvalue().encode("utf-8")) <= SCRIPT_STDOUT_LIMIT
    assert capture.truncated is True


def test_worker_removes_control_token_before_loading_settings(monkeypatch) -> None:
    observed: list[str | None] = []
    monkeypatch.setenv("OPENDESIGN_MCP_CONTROL_TOKEN", "desktop-only")

    def fake_run(request):
        del request
        observed.append(os.getenv("OPENDESIGN_MCP_CONTROL_TOKEN"))
        return WorkerSuccessPayload(
            status="completed",
            stdout="",
            stdoutTruncated=False,
            orientation="zUp",
            warnings=[],
        )

    monkeypatch.setattr("dlubal_rfem_mcp.worker.run_from_installed_rfem", fake_run)
    monkeypatch.setattr("sys.stdin.read", lambda: '{"code":"print(1)"}')

    exit_code = main()

    assert exit_code == 0
    assert observed == [None]
