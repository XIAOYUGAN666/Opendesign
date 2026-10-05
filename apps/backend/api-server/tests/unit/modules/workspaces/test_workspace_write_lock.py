from __future__ import annotations

import asyncio
from threading import Event
from uuid import uuid4

import pytest

from src.modules.workspaces.filesystem.write_lock import workspace_file_operation_lock
from src.modules.workspaces.service import _run_blocking_file_operation


class RecordingSession:
    def __init__(self) -> None:
        self.statements: list[tuple[str, dict[str, int]]] = []

    async def execute(self, statement: object, params: dict[str, int]) -> None:
        self.statements.append((str(statement), params))


@pytest.mark.asyncio
async def test_workspace_file_operation_lock_uses_one_stable_postgresql_xact_lock() -> None:
    workspace_id = uuid4()
    session = RecordingSession()

    async with workspace_file_operation_lock(session, workspace_id):
        assert session.statements

    statement, parameters = session.statements[0]
    assert "pg_advisory_xact_lock" in statement
    assert isinstance(parameters["lock_key"], int)
    assert -(2**63) <= parameters["lock_key"] < 2**63


@pytest.mark.asyncio
async def test_cancellation_waits_for_the_blocking_file_operation_to_finish() -> None:
    started = Event()
    finish = Event()
    completed = Event()

    def blocking_operation() -> None:
        started.set()
        finish.wait()
        completed.set()

    task = asyncio.create_task(_run_blocking_file_operation(blocking_operation))
    assert await asyncio.to_thread(started.wait, 1)
    task.cancel()
    await asyncio.sleep(0)
    assert not task.done()
    finish.set()

    with pytest.raises(asyncio.CancelledError):
        await task
    assert completed.is_set()
