from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Self, cast
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

import src.modules.workspaces.service as service_module
from src.modules.common.exceptions import WorkspaceTaskOverlayStageNotFound
from src.modules.workspaces.enums import WorkspaceTaskOverlayStageState
from src.modules.workspaces.models import WorkspaceTaskOverlayStage
from src.modules.workspaces.schemas import WorkspaceCreate
from src.modules.workspaces.service import WorkspaceService


class _FailingSession:
    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    def begin(self) -> _FailingSession:
        return self

    def add_all(self, instances: object) -> None:
        del instances

    async def flush(self) -> None:
        raise RuntimeError("simulated database failure")


def test_persisted_overlay_stage_string_is_returned_as_a_valid_stage_view() -> None:
    stage = WorkspaceTaskOverlayStage(
        id=uuid4(),
        task_id=uuid4(),
        expected_overlay_version=0,
        logical_run_id=uuid4(),
        body_sha256="0" * 64,
        state="staging",
    )
    assert WorkspaceService._to_task_overlay_stage_view(stage, ()).state == "staging"


@pytest.mark.asyncio
async def test_managed_create_cleans_up_only_its_empty_uuid_directory_after_database_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workspace_id = UUID("11111111-1111-1111-1111-111111111111")
    binding_id = UUID("22222222-2222-2222-2222-222222222222")
    allocated_ids = iter((workspace_id, binding_id))
    monkeypatch.setattr(service_module, "uuid4", lambda: next(allocated_ids))
    session_factory = cast(async_sessionmaker[AsyncSession], lambda: _FailingSession())
    service = WorkspaceService(session_factory, tmp_path)

    with pytest.raises(RuntimeError, match="simulated database failure"):
        await service.create_managed(WorkspaceCreate(kind="managed", name="Bridge Study"))

    managed_workspace_directory = tmp_path / "workspaces" / str(workspace_id)
    assert not managed_workspace_directory.exists()
    assert not (tmp_path / "workspaces" / "Bridge Study").exists()


class _ScalarSession:
    def __init__(self, result: object) -> None:
        self.result = result

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    def begin(self) -> _ScalarSession:
        return self

    async def scalar(self, _statement: object) -> object:
        return self.result

    async def flush(self) -> None:
        return None


@pytest.mark.asyncio
async def test_workspace_task_draft_requires_exact_sealed_current_overlay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    task_id = uuid4()
    logical_run_id = uuid4()
    interrupt_id = "approval-request-1"
    task = SimpleNamespace(id=task_id, overlay_version=5)
    workspace = object()
    binding = object()
    stage = SimpleNamespace(
        id=uuid4(),
        task_id=task_id,
        logical_run_id=logical_run_id,
        interrupt_id=interrupt_id,
        expected_overlay_version=4,
        state=WorkspaceTaskOverlayStageState.SEALED,
    )
    session_factory = cast(async_sessionmaker[AsyncSession], lambda: _ScalarSession(stage))
    service = WorkspaceService(session_factory, tmp_path)

    async def lock_task(_session: object, _task_id: UUID):
        return task, workspace, binding

    async def validate_task(*_args: object) -> None:
        return None

    monkeypatch.setattr(service, "_lock_workspace_task", lock_task)
    monkeypatch.setattr(service, "_validate_workspace_task", validate_task)

    result = await service.get_workspace_task_draft(task_id, logical_run_id, interrupt_id)

    assert result.task_id == task_id
    assert result.logical_run_id == logical_run_id
    assert result.interrupt_id == interrupt_id
    assert result.overlay_version == 5
    assert result.state == "sealed"


@pytest.mark.asyncio
async def test_workspace_task_draft_rejects_unsealed_or_stale_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    task_id = uuid4()
    logical_run_id = uuid4()
    stage = SimpleNamespace(
        id=uuid4(),
        task_id=task_id,
        logical_run_id=logical_run_id,
        interrupt_id="approval-request-1",
        expected_overlay_version=3,
        state=WorkspaceTaskOverlayStageState.STAGING,
    )
    session_factory = cast(async_sessionmaker[AsyncSession], lambda: _ScalarSession(stage))
    service = WorkspaceService(session_factory, tmp_path)

    async def lock_task(_session: object, _task_id: UUID):
        return SimpleNamespace(id=task_id, overlay_version=5), object(), object()

    async def validate_task(*_args: object) -> None:
        return None

    monkeypatch.setattr(service, "_lock_workspace_task", lock_task)
    monkeypatch.setattr(service, "_validate_workspace_task", validate_task)

    with pytest.raises(WorkspaceTaskOverlayStageNotFound):
        await service.get_workspace_task_draft(task_id, logical_run_id, "approval-request-1")
