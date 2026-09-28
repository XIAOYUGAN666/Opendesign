from __future__ import annotations

import logging
from uuid import uuid4

import pytest

from app.workspace_runtime.timing import RuntimeTiming


def test_runtime_timing_reports_allowlisted_intervals_without_sensitive_values(
    caplog: pytest.LogCaptureFixture,
) -> None:
    run_id = uuid4()
    thread_id = uuid4()
    timing = RuntimeTiming(run_id=run_id, thread_id=thread_id)

    timing.mark("run_admitted")
    timing.mark("first_file_tool")

    assert timing.summary()["run_admitted_to_first_file_tool_ms"] >= 0

    with pytest.raises(ValueError, match="phase"):
        timing.mark("sandbox_id")

    caplog.set_level(logging.DEBUG, logger="app.workspace_runtime.timing")
    timing.log_summary()
    output = caplog.text
    assert str(run_id) in output
    assert str(thread_id) in output
    assert "C:\\private\\workspace\\secret.txt" not in output
    assert "e2b-private-instance-id" not in output


def test_first_tool_uses_its_first_mark_and_last_model_output_uses_latest_mark(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    marks = iter((0, 1_000_000, 5_000_000, 7_000_000, 8_000_000, 9_000_000))
    monkeypatch.setattr("app.workspace_runtime.timing.time.monotonic_ns", lambda: next(marks))
    timing = RuntimeTiming(run_id=uuid4(), thread_id=uuid4())

    timing.mark("run_admitted")
    timing.mark("first_file_tool")
    timing.mark("first_file_tool")
    timing.mark("last_model_output")
    timing.mark("last_model_output")
    timing.mark("workspace_collect_started")

    assert timing.summary()["run_admitted_to_first_file_tool_ms"] == 1
    assert timing.summary()["last_model_output_to_collect_ms"] == 1
