from __future__ import annotations

from types import SimpleNamespace

import pytest

from dlubal_rfem_mcp_server.script_runner import (
    ScriptExecutionError,
    UnsafeScriptError,
    run_script,
    validate_code_ast,
)


class FakeApp:
    def value(self) -> int:
        return 42


@pytest.mark.parametrize(
    "code",
    [
        "import os",
        "from pathlib import Path",
        "open('secret.txt')",
        "getattr(app, 'value')()",
        "app.__class__",
        "().__class__.__bases__",
        "os.system('whoami')",
    ],
)
def test_validate_code_ast_rejects_unsafe_constructs(code: str) -> None:
    with pytest.raises(UnsafeScriptError):
        validate_code_ast(code)


def test_run_script_exposes_only_app_rfem_math_and_safe_builtins() -> None:
    result = run_script(
        "values = [app.value(), math.ceil(1.2), rfem.answer]\nprint(values)",
        app=FakeApp(),
        rfem_module=SimpleNamespace(answer=7),
        timeout_seconds=1,
    )

    assert result == "Output:\n[42, 2, 7]\n"


def test_run_script_returns_no_output_message() -> None:
    result = run_script(
        "value = app.value()",
        app=FakeApp(),
        rfem_module=SimpleNamespace(),
        timeout_seconds=1,
    )

    assert result == "Command executed. (No textual output)"


def test_run_script_times_out_pure_python_loop() -> None:
    with pytest.raises(TimeoutError, match="longer than"):
        run_script(
            "while True:\n    pass",
            app=FakeApp(),
            rfem_module=SimpleNamespace(),
            timeout_seconds=0.05,
        )


def test_run_script_truncates_stdout() -> None:
    result = run_script(
        "print('x' * 100)",
        app=FakeApp(),
        rfem_module=SimpleNamespace(),
        timeout_seconds=1,
        output_limit=20,
    )

    assert len(result) < 80
    assert "[output truncated]" in result


def test_run_script_redacts_runtime_exception_message() -> None:
    with pytest.raises(ScriptExecutionError, match="ValueError") as exc_info:
        run_script(
            "raise ValueError('api-key-secret')",
            app=FakeApp(),
            rfem_module=SimpleNamespace(),
            timeout_seconds=1,
        )

    assert "api-key-secret" not in str(exc_info.value)
