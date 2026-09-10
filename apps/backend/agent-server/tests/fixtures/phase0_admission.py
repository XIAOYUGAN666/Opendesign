from __future__ import annotations

import asyncio
import os


class AdmissionProbe:
    """Test-only single-process admission model for Phase 0 fixture graphs."""

    def __init__(self, *, revision: int = 0, open: bool = True) -> None:
        self._lock = asyncio.Lock()
        self._open = open
        self._revision = revision
        self._tickets: set[str] = set()
        self._tickets_empty = asyncio.Event()
        self._tickets_empty.set()
        self.create_started = asyncio.Event()
        self.closed = asyncio.Event()
        self.rejected = asyncio.Event()
        if not open:
            self.closed.set()
        self._allow_create_finish = asyncio.Event()
        self._allow_create_finish.set()
        self._allow_cleanup_finish = asyncio.Event()
        self._allow_cleanup_finish.set()
        self._fail_cleanup = False
        self._fail_store = False
        self._provider_create_count = 0
        self._rejected_count = 0
        self._last_rejection: str | None = None

    async def admit(self, ticket: str) -> int:
        async with self._lock:
            if not self._open:
                self._rejected_count += 1
                self._last_rejection = "PERMISSION_PROFILE_BUSY"
                self.rejected.set()
                raise RuntimeError("PERMISSION_PROFILE_BUSY")
            self._tickets.add(ticket)
            self._tickets_empty.clear()
            return self._revision

    async def release(self, ticket: str) -> None:
        async with self._lock:
            self._tickets.discard(ticket)
            if not self._tickets:
                self._tickets_empty.set()

    async def close(self) -> frozenset[str]:
        async with self._lock:
            self._open = False
            self.closed.set()
            return frozenset(self._tickets)

    async def finish(self, *, cleanup_confirmed: bool, store_committed: bool) -> None:
        async with self._lock:
            if self._tickets or not cleanup_confirmed or not store_committed:
                raise RuntimeError("RECOVERY_REQUIRED")
            self._revision += 1
            self._open = True
            self.closed.clear()

    async def prepare(self, ticket: str) -> None:
        async with self._lock:
            if ticket not in self._tickets:
                raise RuntimeError("RECOVERY_REQUIRED")
            self._provider_create_count += 1
            self.create_started.set()
        await self._allow_create_finish.wait()

    async def wait_for_tickets_empty(self) -> None:
        await asyncio.wait_for(self._tickets_empty.wait(), timeout=5)

    async def wait_for_cleanup_finish(self) -> None:
        await asyncio.wait_for(self._allow_cleanup_finish.wait(), timeout=5)

    async def configure(self, **values: bool) -> None:
        async with self._lock:
            for name, value in values.items():
                if name == "allow_create_finish":
                    (self._allow_create_finish.set if value else self._allow_create_finish.clear)()
                elif name == "allow_cleanup_finish":
                    (self._allow_cleanup_finish.set if value else self._allow_cleanup_finish.clear)()
                elif name == "fail_cleanup":
                    self._fail_cleanup = value
                elif name == "fail_store":
                    self._fail_store = value
                else:
                    raise ValueError(f"unknown control: {name}")

    async def should_fail_cleanup(self) -> bool:
        async with self._lock:
            return self._fail_cleanup

    async def should_fail_store(self) -> bool:
        async with self._lock:
            return self._fail_store

    async def reconcile(self, revision: int) -> None:
        async with self._lock:
            if self._tickets:
                raise RuntimeError("RECOVERY_REQUIRED")
            self._revision = revision
            self._open = True
            self.closed.clear()

    async def sync_revision(self, revision: int) -> None:
        async with self._lock:
            if self._open:
                self._revision = revision

    async def status(self) -> dict[str, object]:
        async with self._lock:
            return {
                "open": self._open,
                "revision": self._revision,
                "tickets": sorted(self._tickets),
                "provider_create_count": self._provider_create_count,
                "rejected_count": self._rejected_count,
                "last_rejection": self._last_rejection,
            }


admission = AdmissionProbe(open=os.getenv("PHASE0_ADMISSION_START_CLOSED") != "1")
