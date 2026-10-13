from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from app.agent.plugin_runtime.types import (
    ConnectorDescriptorV1,
    HostSnapshotV1,
    InstalledPluginPublicationV1,
    VerifiedToolPreviewV1,
)


class PluginRuntimeError(RuntimeError):
    def __init__(self, category: str):
        self.category = category
        super().__init__(category)


@dataclass(slots=True)
class Attachment:
    descriptor: ConnectorDescriptorV1
    catalog: Any = None
    status: str = "attaching"
    draining: bool = False
    revoked: bool = False
    in_flight: int = 0


class PluginRegistry:
    """One Agent process owns host revision, monotonic lease and call admission."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self.lock = asyncio.Lock()
        self.host_generation: str | None = None
        self.revision = 0
        self.expires_at = 0.0
        self._retired_hosts: set[str] = set()
        self._highest_generation: dict[str, int] = {}
        self._attachments: dict[str, Attachment] = {}
        self._publications: dict[str, VerifiedToolPreviewV1] = {}

    async def publish(self, publication: InstalledPluginPublicationV1):
        preview = VerifiedToolPreviewV1(publication)
        async with self.lock:
            self._publications[publication.identity.packageId] = preview

    async def preview(self, package_id: str) -> VerifiedToolPreviewV1:
        async with self.lock:
            preview = self._publications.get(package_id)
            if preview is None:
                raise PluginRuntimeError("missingValidatedPublication")
            return VerifiedToolPreviewV1(preview.publication)

    @asynccontextmanager
    async def publication_boundary(self, preview: VerifiedToolPreviewV1):
        async with self.lock:
            if (
                self._publications.get(preview.publication.identity.packageId)
                != preview
            ):
                raise PluginRuntimeError("publicationChanged")
            yield

    def _live(self):
        if self.clock() >= self.expires_at:
            raise PluginRuntimeError("leaseExpired")

    def _current(self, descriptor: ConnectorDescriptorV1) -> Attachment:
        self._live()
        entry = self._attachments.get(descriptor.connectorInstanceId)
        if entry is None or entry.revoked or entry.descriptor != descriptor:
            raise PluginRuntimeError("generationChanged")
        if entry.draining:
            raise PluginRuntimeError("connectorDraining")
        if entry.status != "attached":
            raise PluginRuntimeError("connectorUnavailable")
        return entry

    async def replace(self, snapshot: HostSnapshotV1):
        async with self.lock:
            same_host = snapshot.hostGeneration == self.host_generation
            if snapshot.hostGeneration in self._retired_hosts:
                raise PluginRuntimeError("hostRevoked")
            if same_host and snapshot.revision <= self.revision:
                raise PluginRuntimeError("staleRevision")
            for descriptor in snapshot.connectors:
                old = self._attachments.get(descriptor.connectorInstanceId)
                highest = self._highest_generation.get(
                    descriptor.connectorInstanceId, 0
                )
                if descriptor.generation <= highest and not (
                    same_host
                    and old
                    and not old.revoked
                    and not old.draining
                    and descriptor == old.descriptor
                    and self.clock() < self.expires_at
                ):
                    raise PluginRuntimeError("generationChanged")
            next_entries = {}
            for descriptor in snapshot.connectors:
                old = self._attachments.get(descriptor.connectorInstanceId)
                if (
                    same_host
                    and old
                    and old.descriptor == descriptor
                    and not old.draining
                ):
                    next_entries[descriptor.connectorInstanceId] = old
                else:
                    next_entries[descriptor.connectorInstanceId] = Attachment(
                        descriptor
                    )
                self._highest_generation[descriptor.connectorInstanceId] = (
                    descriptor.generation
                )
            for identity, old in self._attachments.items():
                if next_entries.get(identity) is not old:
                    old.revoked = True
            if not same_host and self.host_generation is not None:
                self._retired_hosts.add(self.host_generation)
            self._attachments = next_entries
            self.host_generation = snapshot.hostGeneration
            self.revision = snapshot.revision
            self.expires_at = self.clock() + 30.0

    async def attached(
        self,
        host: str,
        revision: int,
        descriptor: ConnectorDescriptorV1,
        catalog: Any,
        *,
        error: str | None = None,
    ) -> bool:
        async with self.lock:
            entry = self._attachments.get(descriptor.connectorInstanceId)
            if (
                self.host_generation != host
                or self.revision != revision
                or not entry
                or entry.descriptor != descriptor
                or entry.draining
                or self.clock() >= self.expires_at
            ):
                return False
            entry.catalog = catalog if error is None else None
            entry.status = error or "attached"
            return True

    async def renew(self, host: str, revision: int):
        async with self.lock:
            if self.host_generation != host or self.revision != revision:
                raise PluginRuntimeError("staleRevision")
            self._live()
            self.expires_at = self.clock() + 30.0

    async def drain(
        self,
        connector_id: str,
        generation: int,
        *,
        expected_revision: int | None = None,
    ) -> int:
        async with self.lock:
            if expected_revision is not None and self.revision != expected_revision:
                raise PluginRuntimeError("staleRevision")
            entry = self._attachments.get(connector_id)
            if not entry or entry.descriptor.generation != generation:
                raise PluginRuntimeError("generationChanged")
            entry.draining = True
            return entry.in_flight

    async def eligible(self) -> tuple[ConnectorDescriptorV1, ...]:
        async with self.lock:
            if self.clock() >= self.expires_at:
                return ()
            return tuple(
                e.descriptor
                for e in self._attachments.values()
                if e.status == "attached" and not e.draining and not e.revoked
            )

    async def connection(
        self,
        connector_id: str,
        *,
        generation: int | None = None,
        revision: int | None = None,
    ):
        async with self.lock:
            if revision is not None and revision != self.revision:
                raise PluginRuntimeError("staleRevision")
            entry = self._attachments.get(connector_id)
            if entry is None or (
                generation is not None and entry.descriptor.generation != generation
            ):
                raise PluginRuntimeError("generationChanged")
            self._current(entry.descriptor)
            return entry.descriptor, entry.catalog

    async def invalidate(self, descriptor: ConnectorDescriptorV1, category: str):
        async with self.lock:
            entry = self._attachments.get(descriptor.connectorInstanceId)
            if entry is not None and entry.descriptor == descriptor:
                entry.status = category

    @asynccontextmanager
    async def configuration(self, descriptor: ConnectorDescriptorV1):
        async with self.lock:
            self._current(descriptor)
            yield

    async def status(self) -> dict[str, Any]:
        async with self.lock:
            expired = self.clock() >= self.expires_at
            return {
                "schemaVersion": 1,
                "hostGeneration": self.host_generation,
                "revision": self.revision,
                "leaseActive": not expired,
                "connectors": [
                    {
                        "connectorInstanceId": e.descriptor.connectorInstanceId,
                        "generation": e.descriptor.generation,
                        "status": "leaseExpired"
                        if expired
                        else "draining"
                        if e.draining
                        else e.status,
                        "inFlight": e.in_flight,
                    }
                    for e in self._attachments.values()
                ],
            }

    @asynccontextmanager
    async def admit(self, descriptor: ConnectorDescriptorV1):
        async with self.lock:
            entry = self._current(descriptor)
            entry.in_flight += 1
        try:
            yield
            async with self.lock:
                if entry.revoked or self.clock() >= self.expires_at:
                    raise PluginRuntimeError("resultUnknown")
        finally:
            async with self.lock:
                entry.in_flight -= 1
