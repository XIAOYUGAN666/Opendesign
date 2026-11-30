from __future__ import annotations

import asyncio

from src.agent.permission_profile.repository import PermissionProfileRepository
from src.agent.permission_profile.service import ApplicationPermissionProfileService


class ApplicationPermissionProfileComposition:
    """Own the process writer lock shared by settings routes and run snapshots."""

    def __init__(self) -> None:
        self.writer_lock = asyncio.Lock()

    def service(
        self,
        repository: PermissionProfileRepository,
    ) -> ApplicationPermissionProfileService:
        return ApplicationPermissionProfileService(
            repository,
            writer_lock=self.writer_lock,
        )


def create_application_permission_profile_composition() -> (
    ApplicationPermissionProfileComposition
):
    """Create the narrowly scoped process owner shared by graph and control routes."""

    return ApplicationPermissionProfileComposition()


_process_composition: ApplicationPermissionProfileComposition | None = None


def get_application_permission_profile_composition() -> (
    ApplicationPermissionProfileComposition
):
    """Return the process-local settings owner for routes and graph runs."""

    global _process_composition
    if _process_composition is None:
        _process_composition = create_application_permission_profile_composition()
    return _process_composition
