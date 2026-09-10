from __future__ import annotations

from pathlib import Path
from typing import Self, cast
from uuid import UUID

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

import src.modules.projects.service as service_module
from src.modules.projects.schemas import ProjectCreate
from src.modules.projects.service import ProjectService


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


@pytest.mark.asyncio
async def test_managed_create_cleans_up_only_its_empty_uuid_directory_after_database_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project_id = UUID("11111111-1111-1111-1111-111111111111")
    binding_id = UUID("22222222-2222-2222-2222-222222222222")
    allocated_ids = iter((project_id, binding_id))
    monkeypatch.setattr(service_module, "uuid4", lambda: next(allocated_ids))
    session_factory = cast(async_sessionmaker[AsyncSession], lambda: _FailingSession())
    service = ProjectService(session_factory, tmp_path)

    with pytest.raises(RuntimeError, match="simulated database failure"):
        await service.create_managed(ProjectCreate(kind="managed", name="Bridge Study"))

    managed_project_directory = tmp_path / "projects" / str(project_id)
    assert not managed_project_directory.exists()
    assert not (tmp_path / "projects" / "Bridge Study").exists()
