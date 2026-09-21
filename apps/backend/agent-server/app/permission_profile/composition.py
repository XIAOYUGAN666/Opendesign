import asyncio
import threading
from typing import Any

from app.permission_profile.admission import ApplicationAdmissionCoordinator
from app.permission_profile.repository import PermissionProfileRepository
from app.permission_profile.service import (
    ApplicationPermissionProfileService,
    Phase4OfflineProfileTransitionPort,
    SandboxProfileTransitionPort,
)


class _LoopBoundAsyncLock:
    """An async lock that dynamically binds to the active event loop of the current thread."""

    def __init__(self) -> None:
        self._locks: dict[asyncio.AbstractEventLoop, asyncio.Lock] = {}
        self._mutex = threading.Lock()

    def _get_lock(self) -> asyncio.Lock:
        loop = asyncio.get_running_loop()
        with self._mutex:
            lock = self._locks.get(loop)
            if lock is None:
                lock = asyncio.Lock()
                self._locks[loop] = lock
            return lock

    async def __aenter__(self) -> None:
        await self._get_lock().acquire()

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self._get_lock().release()


class ApplicationPermissionProfileComposition:
    """Own the one process-local admission coordinator and writer lock."""

    def __init__(self) -> None:
        self.coordinator = ApplicationAdmissionCoordinator()
        self.writer_lock = _LoopBoundAsyncLock()

    def service(
        self,
        repository: PermissionProfileRepository,
        transition_port: SandboxProfileTransitionPort | None = None,
    ) -> ApplicationPermissionProfileService:
        return ApplicationPermissionProfileService(
            repository,
            self.coordinator,
            transition_port or Phase4OfflineProfileTransitionPort(),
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
    """Return the one process-local admission owner for routes and graph runs."""

    global _process_composition
    if _process_composition is None:
        _process_composition = create_application_permission_profile_composition()
    return _process_composition
