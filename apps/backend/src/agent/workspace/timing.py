from __future__ import annotations

import logging
import time
from uuid import UUID

_logger = logging.getLogger(__name__)

_PHASES = frozenset(
    {
        "run_admitted",
        "first_file_tool",
        "api_snapshot_started",
        "api_snapshot_finished",
        "sandbox_create_started",
        "sandbox_create_finished",
        "sandbox_connect_started",
        "sandbox_connect_finished",
        "workspace_seed_started",
        "workspace_seed_finished",
        "last_model_output",
        "workspace_collect_started",
        "workspace_collect_finished",
        "workspace_apply_started",
        "workspace_apply_finished",
        "run_terminal_started",
        "run_terminal_finished",
        "sandbox_kill_started",
        "sandbox_kill_finished",
    }
)

_INTERVALS = (
    ("run_admitted", "first_file_tool", "run_admitted_to_first_file_tool_ms"),
    ("api_snapshot_started", "api_snapshot_finished", "api_snapshot_ms"),
    ("sandbox_create_started", "sandbox_create_finished", "sandbox_create_ms"),
    ("sandbox_connect_started", "sandbox_connect_finished", "sandbox_connect_ms"),
    ("workspace_seed_started", "workspace_seed_finished", "workspace_seed_ms"),
    (
        "last_model_output",
        "workspace_collect_started",
        "last_model_output_to_collect_ms",
    ),
    (
        "workspace_collect_started",
        "workspace_collect_finished",
        "workspace_collect_ms",
    ),
    ("workspace_apply_started", "workspace_apply_finished", "workspace_apply_ms"),
    ("run_terminal_started", "run_terminal_finished", "run_terminal_ms"),
    ("sandbox_kill_started", "sandbox_kill_finished", "sandbox_kill_ms"),
)


class RuntimeTiming:
    """Collect redacted monotonic durations for one Agent run."""

    def __init__(self, *, run_id: UUID, thread_id: UUID) -> None:
        self.run_id = run_id
        self.thread_id = thread_id
        self._marks: dict[str, int] = {}

    def mark(self, phase: str) -> None:
        if phase not in _PHASES:
            raise ValueError("unknown workspace runtime timing phase")
        try:
            timestamp = time.monotonic_ns()
            if phase == "last_model_output":
                self._marks[phase] = timestamp
            else:
                self._marks.setdefault(phase, timestamp)
        except Exception:
            # Instrumentation must never change the outcome of an Agent run.
            _logger.debug("workspace runtime timing clock unavailable")

    def summary(self) -> dict[str, int]:
        durations: dict[str, int] = {}
        for start, finish, name in _INTERVALS:
            start_ns = self._marks.get(start)
            finish_ns = self._marks.get(finish)
            if start_ns is None or finish_ns is None:
                continue
            durations[name] = max(0, finish_ns - start_ns) // 1_000_000
        return durations

    def log_summary(self) -> None:
        try:
            _logger.info(
                "workspace runtime timing run_id=%s thread_id=%s segments_ms=%s",
                self.run_id,
                self.thread_id,
                self.summary(),
            )
        except Exception:
            # Logging backends are also observational and may be unavailable.
            return
