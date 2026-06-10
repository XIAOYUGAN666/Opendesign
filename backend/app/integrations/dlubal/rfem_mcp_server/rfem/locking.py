from __future__ import annotations

import threading
from collections.abc import Callable


class RFEMExecutionLock:
    def __init__(self, *, wait_timeout_seconds: float = 15.0) -> None:
        self._lock = threading.Lock()
        self.wait_timeout_seconds = wait_timeout_seconds

    def acquire(self, action: str) -> Callable[[], None]:
        acquired = self._lock.acquire(timeout=self.wait_timeout_seconds)
        if not acquired:
            raise TimeoutError(f"RFEM_BUSY: could not acquire RFEM lock for {action}")
        return self._lock.release
