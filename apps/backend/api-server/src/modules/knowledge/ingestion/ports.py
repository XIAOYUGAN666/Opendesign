from __future__ import annotations

from typing import Protocol
from uuid import UUID

from src.modules.knowledge.artifacts.store import StagedSource


class LocalFileSourcePort(Protocol):
    def stage(self, job_id: UUID, selected_path: str) -> StagedSource: ...
