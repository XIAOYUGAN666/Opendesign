from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from app.agent.plugin_runtime.types import (
    ConnectorDescriptorV1,
    ConnectorDescriptorV2,
    HostSnapshotV1,
    HostSnapshotV2,
    InstalledPluginPublicationV1,
    MaintenanceCompletionV1,
    MaintenanceDecisionV1,
    MaintenanceRequestV1,
    PluginIdentityV2,
    PluginResourceReferenceV2,
    VerifiedToolPreviewV1,
)

_MAX_MAINTENANCE_RECEIPTS = 128
_MAX_PENDING_SNAPSHOT_HOSTS = 128
logger = logging.getLogger(__name__)


class PluginRuntimeError(RuntimeError):
    def __init__(self, category: str):
        self.category = category
        super().__init__(category)


@dataclass(slots=True)
class Attachment:
    descriptor: ConnectorDescriptorV1
    host_generation: str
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
        self._scopes: dict[str, tuple[str, tuple[Attachment, ...]]] = {}
        self._scope_assets: dict[str, tuple[PluginResourceReferenceV2, ...]] = {}
        self._closing_scopes: set[str] = set()
        self._inventory = None
        self._known: dict[str, Attachment] = {}
        self._known_publications = {}
        self._observations = {}
        self._maintenance = {}
        self._scope_epochs = {}
        self._admissions = {}
        self._thread_epochs = {}
        self._required_observations = {}
        self._blocked_resources = set()
        self._removed_publications = {}
        # Completed control ACKs only: never grants, tool permits or durable state.
        self._maintenance_receipts: dict[str, tuple[str, str, str]] = {}
        # One accepted control publication, not a replay grant or a live lease.
        self._snapshot_receipt: bytes | None = None
        # A negative ACK abandons that request before a late PUT can commit.
        self._abandoned_snapshot_revisions: dict[str, int] = {}

    @staticmethod
    def _snapshot_digest(snapshot: HostSnapshotV2) -> bytes:
        payload = snapshot.model_dump(mode="json")
        # SecretStr fields are excluded from normal serialization. Include the
        # exact transport credential in this private digest, never in output.
        for item, descriptor in zip(
            payload["connectors"], snapshot.connectors, strict=True
        ):
            item["bearerToken"] = descriptor.bearerToken.get_secret_value()
        return hashlib.sha256(
            json.dumps(
                payload,
                sort_keys=True,
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        ).digest()

    @staticmethod
    def resource(descriptor):
        return PluginResourceReferenceV2.model_validate(
            descriptor.model_dump(include=set(PluginResourceReferenceV2.model_fields))
        )

    @staticmethod
    def resource_key(resource):
        return resource.model_dump_json()

    @classmethod
    def same_transport(cls, left, right):
        if not isinstance(left, ConnectorDescriptorV2) or not isinstance(
            right, ConnectorDescriptorV2
        ):
            return left == right
        return (
            cls.resource(left) == cls.resource(right)
            and left.connectorInstanceId == right.connectorInstanceId
            and left.generation == right.generation
            and left.url == right.url
            and left.bearerToken == right.bearerToken
            and left.ordinaryConfiguration == right.ordinaryConfiguration
        )

    def _maintained(self, descriptor):
        identity = self.resource(descriptor).identity
        return any(
            grant[0].resource.identity == identity
            for grant in self._maintenance.values()
        )

    def _maintenance_observation_anchor(self, key):
        """An original grant may settle its already-observed cold resource."""
        grant = self._maintenance.get(key)
        prior = self._observations.get(key)
        if (
            grant
            and grant[1] == self.host_generation
            and prior
            and 0
            < grant[0].resource.resourceRevision
            <= grant[0].resource.configurationRevision
            and grant[0].resource == prior[0].resource
            and prior[0].generation > 0
            and prior[0].sequence > 0
        ):
            return prior[0]
        return None

    def _resource_idle(self, key, observations=None):
        observations = self._observations if observations is None else observations
        entry = self._known.get(key)
        if entry is None:
            installation = (self._inventory or {}).get(key)
            if not installation:
                anchor = self._maintenance_observation_anchor(key)
                observation = observations.get(key)
                required = self._required_observations.get(key, {})
                return bool(
                    anchor
                    and observation
                    and observation[0].generation == anchor.generation
                    and observation[0].sequence > 0
                    and observation[0].state == "idle"
                    and self.clock() < observation[1]
                    and all(
                        generation == observation[0].generation
                        and observation[0].sequence > sequence
                        for generation, sequence in required.items()
                    )
                )
            no_history = not any(
                known.descriptor.identity == installation.resource.identity
                for known in self._known.values()
            )
            if installation.generation == 0 and key not in observations and no_history:
                return True
            if self._unstarted_release_history(key, observations) is not None:
                return True
            observation = observations.get(key)
            return bool(
                no_history
                and observation
                and observation[0].generation == installation.generation
                and observation[0].sequence > 0
                and observation[0].state == "idle"
                and self.clock() < observation[1]
            )
        observation = observations.get(key)
        required = self._required_observations.get(key, {})
        return bool(
            not entry.in_flight
            and observation
            and observation[0].generation == entry.descriptor.generation
            and observation[0].sequence > 0
            and observation[0].state == "idle"
            and self.clock() < observation[1]
            and all(
                generation == observation[0].generation
                and observation[0].sequence > sequence
                for generation, sequence in required.items()
            )
        )

    def _unstarted_release_history(self, key, observations=None):
        """A new signed release may inherit a counter, never an old live process."""
        observations = self._observations if observations is None else observations
        installation = (self._inventory or {}).get(key)
        if (
            installation is None
            or key in self._known
            or key in observations
            or self._required_observations.get(key)
        ):
            return None
        resource = installation.resource
        preview = self._publications.get(resource.identity.packageId)
        if preview is None or self.resource(preview.publication) != resource:
            return None
        history = {
            old_key: entry
            for old_key, entry in self._known.items()
            if entry.descriptor.identity == resource.identity
        }
        if not history or installation.generation != max(
            entry.descriptor.generation for entry in history.values()
        ):
            return None
        if any(
            entry.descriptor.pluginVersion == resource.pluginVersion
            or not entry.revoked
            or not self._resource_idle(old_key, observations)
            for old_key, entry in history.items()
        ):
            return None
        if any(
            entry.descriptor.identity == resource.identity
            for _, entries in self._scopes.values()
            for entry in entries
        ):
            return None
        return tuple(history)

    def _referencing_threads(self, identity: PluginIdentityV2, *, include_assets: bool):
        """Read only under self.lock; closing references still protect resources."""
        threads = {
            thread
            for thread, entries in self._scopes.values()
            if any(
                self.resource(entry.descriptor).identity == identity
                for entry in entries
            )
        }
        if include_assets:
            threads.update(
                self._scopes[reference][0]
                for reference, assets in self._scope_assets.items()
                if any(asset.identity == identity for asset in assets)
            )
        return sorted(threads)

    async def begin_maintenance(self, request: MaintenanceRequestV1):
        async with self.lock:
            if request.operationId in self._maintenance_receipts:
                raise PluginRuntimeError("maintenanceOperationMismatch")
            for original, host, _ in self._maintenance.values():
                if original.operationId == request.operationId:
                    self._live()
                    if original != request or host != self.host_generation:
                        raise PluginRuntimeError("maintenanceOperationMismatch")
                    idle = (
                        self._resource_idle(self.resource_key(request.resource))
                        and all(
                            self._resource_idle(old_key)
                            for old_key, entry in self._known.items()
                            if entry.descriptor.identity == request.resource.identity
                        )
                        and not any(
                            entry.descriptor.identity == request.resource.identity
                            for _, entries in self._scopes.values()
                            for entry in entries
                        )
                    )
                    return MaintenanceDecisionV1(
                        operationId=request.operationId,
                        resource=request.resource,
                        revision=request.expectedRevision,
                        status="granted" if idle else "unverifiable",
                        threadIds=[],
                    )
            key = self.resource_key(request.resource)
            threads = self._referencing_threads(
                request.resource.identity,
                include_assets=request.action
                in {"update", "uninstall", "purge", "activate"},
            )
            status = "unverifiable"
            if (
                request.expectedRevision == self.revision
                and self.clock() < self.expires_at
                and self._inventory is not None
            ):
                maintained = any(
                    grant[0].resource.identity == request.resource.identity
                    for grant in self._maintenance.values()
                )
                if (
                    threads
                    or maintained
                    or (key in self._known and self._known[key].in_flight)
                ):
                    status = "busy"
                elif self._resource_idle(key) and all(
                    self._resource_idle(old_key)
                    for old_key, entry in self._known.items()
                    if entry.descriptor.identity == request.resource.identity
                ):
                    status = "granted"
                    self._maintenance[key] = (
                        request,
                        self.host_generation,
                        self._never_started_grant(request, key),
                    )
            return MaintenanceDecisionV1(
                operationId=request.operationId,
                resource=request.resource,
                revision=self.revision or request.expectedRevision,
                status=status,
                threadIds=threads[:64],
            )

    async def finish_maintenance(self, completion: MaintenanceCompletionV1):
        async with self.lock:
            self._live()
            receipt = self._maintenance_receipts.get(completion.operationId)
            if receipt is not None:
                if receipt[:2] != (self.host_generation, completion.model_dump_json()):
                    raise PluginRuntimeError("maintenanceOperationMismatch")
                return MaintenanceDecisionV1.model_validate_json(receipt[2])
            key = self.resource_key(completion.resource)
            grant = self._maintenance.get(key)
            expected = MaintenanceRequestV1.model_validate(
                completion.model_dump(exclude={"observed"})
            )
            if not grant or grant[:2] != (expected, self.host_generation):
                raise PluginRuntimeError("maintenanceOperationMismatch")
            if key in self._known and self._known[key].in_flight:
                raise PluginRuntimeError("resourceBusy")
            removed_never_run = (
                key not in self._known and self._removed_publications.get(key) == grant
            )
            first_configuration = self._never_started_configuration_completion(
                expected, grant, completion.observed
            )
            unstarted_update = self._never_started_update_completion(expected, grant)
            if (
                not self._resource_idle(key)
                and not removed_never_run
                and not first_configuration
                and not unstarted_update
            ):
                raise PluginRuntimeError("resourceUnverifiable")
            removed = self._removed_publications.get(key) == grant
            retired = (
                {
                    old_key: entry
                    for old_key, entry in self._known.items()
                    if entry.descriptor.identity == completion.resource.identity
                }
                if removed
                else {}
            )
            if removed and (
                any(
                    not entry.revoked or not self._resource_idle(old_key)
                    for old_key, entry in retired.items()
                )
                or any(
                    entry.descriptor.identity == completion.resource.identity
                    for _, entries in self._scopes.values()
                    for entry in entries
                )
            ):
                raise PluginRuntimeError("resourceUnverifiable")
            if completion.observed in {"repairRequired", "pendingActivation"}:
                self._blocked_resources.add(key)
                self._blocked_resources.update(
                    current_key
                    for current_key, installation in (self._inventory or {}).items()
                    if installation.resource.identity == completion.resource.identity
                )
            else:
                self._blocked_resources.discard(key)
            self._maintenance.pop(key)
            self._removed_publications.pop(key, None)
            if removed and completion.observed == "completed":
                for old_key in retired:
                    self._known.pop(old_key)
                    self._known_publications.pop(old_key, None)
                    self._observations.pop(old_key, None)
                    self._required_observations.pop(old_key, None)
                    self._blocked_resources.discard(old_key)
            decision = MaintenanceDecisionV1(
                operationId=completion.operationId,
                resource=completion.resource,
                revision=completion.expectedRevision,
                status="granted",
                threadIds=[],
            )
            if len(self._maintenance_receipts) >= _MAX_MAINTENANCE_RECEIPTS:
                self._maintenance_receipts.pop(next(iter(self._maintenance_receipts)))
            self._maintenance_receipts[completion.operationId] = (
                self.host_generation,
                completion.model_dump_json(),
                decision.model_dump_json(),
            )
            return decision

    def _never_started_grant(self, request, key):
        if request.action == "update" and self._never_started_update_resource(
            request.resource
        ):
            return ("unstartedUpdate",)
        installation = (self._inventory or {}).get(key)
        identity = request.resource.identity
        replacement_history = self._unstarted_release_history(key)
        never_started = bool(
            request.action == "configure"
            and (
                replacement_history is not None
                or (
                    request.resource.resourceRevision == 0
                    and installation
                    and installation.generation == 0
                    and not any(
                        entry.descriptor.identity == identity
                        for entry in self._known.values()
                    )
                    and not any(
                        observation.resource.identity == identity
                        for observation, _ in self._observations.values()
                    )
                    and not self._required_observations.get(key)
                )
            )
        )
        preview = self._publications.get(identity.packageId)
        if (
            not never_started
            or preview is None
            or self.resource(preview.publication) != request.resource
        ):
            return None
        config = preview.publication.configuration
        return (
            *tuple(
                json.dumps(value, sort_keys=True, separators=(",", ":"))
                for value in (config.ordinarySchema, config.values)
            ),
            installation.generation,
            replacement_history or (),
        )

    def _never_started_configuration_completion(self, request, grant, observed):
        """An existing grant may finish after first-Key metadata replaces its reference."""
        identity = request.resource.identity
        if request.action != "configure" or not grant[2]:
            return False
        current = [
            item
            for item in (self._inventory or {}).values()
            if item.resource.identity == identity
        ]
        if len(current) != 1:
            return False
        preview = self._publications.get(identity.packageId)
        if preview is None or self.resource(preview.publication) != current[0].resource:
            return False
        current_key = self.resource_key(current[0].resource)
        if self._required_observations.get(
            current_key
        ) or self._required_observations.get(self.resource_key(request.resource)):
            return False
        config = preview.publication.configuration
        schema, values = (
            json.dumps(value, sort_keys=True, separators=(",", ":"))
            for value in (config.ordinarySchema, config.values)
        )
        if schema != grant[2][0]:
            return False
        mutable_revisions = {
            "configurationRevision",
            "resourceRevision",
            "secretRevision",
        }
        if current[0].resource.model_dump(
            exclude=mutable_revisions
        ) != request.resource.model_dump(exclude=mutable_revisions):
            return False
        prepared = (
            current[0].resource.resourceRevision > 0
            and current[0].resource.configurationRevision > 0
        )
        if prepared:
            target_revision = request.resource.configurationRevision or 1
            if (
                current[0].generation != grant[2][2] + 1
                or current[0].resource.configurationRevision != target_revision
                or current[0].resource.resourceRevision != target_revision
                or (
                    request.resource.configurationRevision > 0 and values != grant[2][1]
                )
            ):
                return False
            unchanged = {"configurationRevision", "resourceRevision"}
            if current[0].resource.model_dump(
                exclude=unchanged
            ) != request.resource.model_dump(exclude=unchanged):
                return False
        elif (
            current[0].generation != grant[2][2]
            or current[0].resource.resourceRevision != request.resource.resourceRevision
            or observed != "compensated"
            and (
                current[0].resource.configurationRevision
                != request.resource.configurationRevision
                or values != grant[2][1]
            )
        ):
            return False
        retired = grant[2][3]
        if any(
            old_key not in self._known
            or not self._known[old_key].revoked
            or not self._resource_idle(old_key)
            for old_key in retired
        ):
            return False
        return (
            not any(
                entry.descriptor.identity == identity
                and old_key not in retired
                and (
                    not prepared
                    or self.resource_key(self.resource(entry.descriptor)) != current_key
                    or entry.descriptor.generation != grant[2][2] + 1
                    or entry.in_flight
                )
                for old_key, entry in self._known.items()
            )
            and not any(
                observation.resource.identity == identity
                and old_key not in retired
                and (
                    not prepared
                    or self.resource_key(observation.resource) != current_key
                    or observation.generation != grant[2][2] + 1
                )
                for old_key, (observation, _) in self._observations.items()
            )
            and not any(
                self.resource(entry.descriptor).identity == identity
                for _, entries in self._scopes.values()
                for entry in entries
            )
        )

    def _never_started_update_resource(self, resource):
        """Authoritative generation-zero metadata is not an idle Connector observation."""
        identity = resource.identity
        current = [
            item
            for item in (self._inventory or {}).values()
            if item.resource.identity == identity
        ]
        preview = self._publications.get(identity.packageId)
        return bool(
            len(current) == 1
            and current[0].resource == resource
            and current[0].generation == 0
            and resource.resourceRevision == 0
            and preview is not None
            and self.resource(preview.publication) == resource
            and not any(
                entry.descriptor.identity == identity for entry in self._known.values()
            )
            and not any(
                observation.resource.identity == identity
                for observation, _ in self._observations.values()
            )
            and not any(
                PluginResourceReferenceV2.model_validate_json(key).identity == identity
                for key, required in self._required_observations.items()
                if required
            )
            and not any(
                entry.descriptor.identity == identity
                for _, entries in self._scopes.values()
                for entry in entries
            )
        )

    def _never_started_update_completion(self, request, grant):
        if request.action != "update" or grant[2] != ("unstartedUpdate",):
            return False
        current = [
            item
            for item in (self._inventory or {}).values()
            if item.resource.identity == request.resource.identity
        ]
        if len(current) != 1:
            return False
        resource = current[0].resource
        # Only an update grant may replace release fields. It cannot prepare a
        # process or silently substitute configuration or credentials.
        return (
            self._never_started_update_resource(resource)
            and resource.configurationRevision == request.resource.configurationRevision
            and resource.secretRevision == request.resource.secretRevision
        )

    async def capture_candidates(self):
        async with self.lock:
            self._live()
            if self._inventory is None:
                raise PluginRuntimeError("scopePreparationUnavailable")
            if any(
                self.resource(
                    self._publications[item.resource.identity.packageId].publication
                )
                != item.resource
                for item in self._inventory.values()
            ):
                raise PluginRuntimeError("publicationChanged")
            return (
                self.host_generation,
                self.revision,
                tuple(
                    self._publications[item.resource.identity.packageId]
                    for item in self._inventory.values()
                    if item.enabled
                ),
            )

    async def snapshot_context(self):
        async with self.lock:
            publications = dict(self._known_publications)
            for preview in self._publications.values():
                publication = preview.publication
                publications[self.resource_key(self.resource(publication))] = (
                    publication
                )
            return {"resourcePublications": publications}

    async def pin_inputs(
        self, thread_id, scope_ref, host, revision, inputs, *, expected_previews=None
    ):
        async with self.lock:
            self._live()
            if host != self.host_generation or revision != self.revision:
                raise PluginRuntimeError("staleRevision")
            if scope_ref in self._scopes:
                raise PluginRuntimeError("scopeAlreadyAcquired")
            if (
                expected_previews is not None
                and tuple(
                    self._publications[item.resource.identity.packageId]
                    for item in self._inventory.values()
                    if item.enabled
                )
                != expected_previews
            ):
                raise PluginRuntimeError("publicationChanged")
            assets = tuple(
                self.resource(preview.publication)
                for preview in expected_previews or ()
            )
            if any(self._maintained(asset) for asset in assets):
                raise PluginRuntimeError("resourceInMaintenance")
            entries = []
            for plugin in inputs:
                if (
                    self._publications.get(
                        plugin.preview.publication.identity.packageId
                    )
                    != plugin.preview
                ):
                    raise PluginRuntimeError("publicationChanged")
                entry = self._current(plugin.descriptor)
                if self._maintained(entry.descriptor):
                    raise PluginRuntimeError("resourceInMaintenance")
                if (
                    self.resource_key(self.resource(entry.descriptor))
                    in self._blocked_resources
                ):
                    raise PluginRuntimeError("resourceNotReady")
                entries.append(entry)
            self._scopes[scope_ref] = (str(thread_id), tuple(entries))
            self._scope_assets[scope_ref] = assets
            self._scope_epochs[scope_ref] = 0
            self._admissions[scope_ref] = set()
            thread = str(thread_id)
            self._thread_epochs[thread] = self._thread_epochs.get(thread, 0) + 1

    async def resource_connection(self, resource):
        async with self.lock:
            self._live()
            entry = self._known.get(self.resource_key(resource))
            if (
                entry is None
                or entry.revoked
                or entry.draining
                or entry.status != "attached"
            ):
                raise PluginRuntimeError("resourceNotReady")
            return entry.descriptor.model_copy(deep=True)

    async def acquire_scope(self, scope):
        async with self.lock:
            if scope.reference in self._scopes:
                raise PluginRuntimeError("scopeAlreadyAcquired")
            entries = tuple(
                self._current(plugin.descriptor) for plugin in scope._plugins
            )
            if any(self._maintained(entry.descriptor) for entry in entries):
                raise PluginRuntimeError("resourceInMaintenance")
            self._scopes[scope.reference] = (str(scope.thread_id), entries)
            self._scope_epochs[scope.reference] = 0
            self._admissions[scope.reference] = set()
            thread = str(scope.thread_id)
            self._thread_epochs[thread] = self._thread_epochs.get(thread, 0) + 1

    async def release_scope(self, scope_ref: str):
        async with self.lock:
            self._scopes.pop(scope_ref, None)
            self._scope_assets.pop(scope_ref, None)
            self._closing_scopes.discard(scope_ref)
            self._scope_epochs.pop(scope_ref, None)
            self._admissions.pop(scope_ref, None)

    async def register_admission(self, scope_ref: str) -> str:
        from uuid import uuid4

        async with self.lock:
            if scope_ref not in self._scopes or scope_ref in self._closing_scopes:
                raise PluginRuntimeError("scopeUnavailable")
            reference = "pa_" + uuid4().hex
            self._admissions[scope_ref].add(reference)
            self._scope_epochs[scope_ref] += 1
            thread = self._scopes[scope_ref][0]
            self._thread_epochs[thread] = self._thread_epochs.get(thread, 0) + 1
            return reference

    async def settlement_boundary(self, scope_ref):
        async with self.lock:
            thread, _ = self._scopes[scope_ref]
            return self._thread_epochs[thread], frozenset(self._admissions[scope_ref])

    async def require_open_scope(self, scope_ref):
        async with self.lock:
            if scope_ref not in self._scopes or scope_ref in self._closing_scopes:
                raise PluginRuntimeError("scopeUnavailable")

    async def scope_closing(self, scope_ref):
        async with self.lock:
            return scope_ref in self._closing_scopes

    async def close_scope(self, scope_ref):
        """Reject-only admission cleanup; caller already owns this scope."""
        async with self.lock:
            if scope_ref in self._scopes:
                self._closing_scopes.add(scope_ref)

    async def settle_scope(self, scope_ref, epoch, confirmed, *, release=True):
        async with self.lock:
            scope = self._scopes.get(scope_ref)
            if scope is None:
                return False
            thread, entries = scope
            if self._thread_epochs[thread] != epoch or not self._admissions[
                scope_ref
            ].issubset(confirmed):
                return False
            for entry in entries:
                key = self.resource_key(self.resource(entry.descriptor))
                if (
                    entry.revoked
                    or self._known.get(key) is not entry
                    or entry.in_flight
                    or key in self._maintenance
                    or not self._resource_idle(key)
                ):
                    return False
            if release:
                self._scopes.pop(scope_ref)
                self._scope_assets.pop(scope_ref, None)
                self._scope_epochs.pop(scope_ref)
                self._admissions.pop(scope_ref)
                self._closing_scopes.discard(scope_ref)
            else:
                self._closing_scopes.add(scope_ref)
            return True

    @asynccontextmanager
    async def admit_scope(self, descriptor, *, scope_ref: str):
        async with self.lock:
            self._live()
            scope = self._scopes.get(scope_ref)
            entry = (
                next(
                    (
                        entry
                        for entry in scope[1]
                        if self.resource(entry.descriptor) == self.resource(descriptor)
                    ),
                    None,
                )
                if scope
                else None
            )
            if entry is None or entry.revoked or scope_ref in self._closing_scopes:
                raise PluginRuntimeError("scopeUnavailable")
            if entry.descriptor != descriptor:
                raise PluginRuntimeError("generationChanged")
            if entry.draining or entry.status != "attached":
                raise PluginRuntimeError("connectorUnavailable")
            if self._maintained(descriptor):
                raise PluginRuntimeError("resourceInMaintenance")
            if self.resource_key(self.resource(descriptor)) in self._blocked_resources:
                raise PluginRuntimeError("resourceNotReady")
            entry.in_flight += 1
            key = self.resource_key(self.resource(descriptor))
            observation = self._observations.get(key)
            sequence = (
                observation[0].sequence
                if observation and observation[0].generation == descriptor.generation
                else 0
            )
            required = self._required_observations.setdefault(key, {})
            required[descriptor.generation] = max(
                sequence, required.get(descriptor.generation, 0)
            )
        try:
            yield
            async with self.lock:
                if entry.revoked or self.clock() >= self.expires_at:
                    raise PluginRuntimeError("resultUnknown")
        finally:
            async with self.lock:
                entry.in_flight -= 1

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

    async def preview_with_active_threads(self, identity: PluginIdentityV2):
        """Atomic safe navigation hint, not proof of idle or maintenance authority."""
        async with self.lock:
            preview = self._publications.get(identity.packageId)
            if preview is None:
                raise PluginRuntimeError("missingValidatedPublication")
            if preview.publication.identity != identity:
                raise PluginRuntimeError("publicationChanged")
            return (
                VerifiedToolPreviewV1(preview.publication),
                self._referencing_threads(identity, include_assets=True)[:64],
            )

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
        receipt = (
            self._snapshot_digest(snapshot)
            if isinstance(snapshot, HostSnapshotV2)
            else None
        )
        async with self.lock:
            same_host = snapshot.hostGeneration == self.host_generation
            if snapshot.hostGeneration in self._retired_hosts:
                raise PluginRuntimeError("hostRevoked")
            if snapshot.revision <= self._abandoned_snapshot_revisions.get(
                snapshot.hostGeneration, 0
            ):
                raise PluginRuntimeError("staleRevision")
            if same_host and snapshot.revision <= self.revision:
                raise PluginRuntimeError("staleRevision")
            if isinstance(snapshot, HostSnapshotV2):
                inventory = {}
                for installation in snapshot.installations:
                    resource = installation.resource
                    preview = self._publications.get(resource.identity.packageId)
                    if (
                        preview is None
                        or self.resource(preview.publication) != resource
                    ):
                        raise PluginRuntimeError("publicationResourceMismatch")
                    inventory[self.resource_key(resource)] = installation
                missing = set(self._publications) - {
                    item.resource.identity.packageId for item in snapshot.installations
                }
                removals = {}
                for descriptor in snapshot.connectors:
                    key = self.resource_key(self.resource(descriptor))
                    if key not in inventory and key not in self._known:
                        raise PluginRuntimeError("resourceNotReady")
                observations = dict(self._observations) if same_host else {}
                for observation in snapshot.executionObservations:
                    key = self.resource_key(observation.resource)
                    descriptor = next(
                        (
                            item
                            for item in snapshot.connectors
                            if self.resource(item) == observation.resource
                        ),
                        None,
                    )
                    known = self._known.get(key)
                    installed = inventory.get(key)
                    anchor = (
                        self._maintenance_observation_anchor(key) if same_host else None
                    )
                    if descriptor is None and known is None and installed is None:
                        if anchor is None:
                            raise PluginRuntimeError("unknownExecutionResource")
                        generation = anchor.generation
                    else:
                        generation = (
                            descriptor.generation
                            if descriptor
                            else known.descriptor.generation
                            if known
                            else installed.generation
                        )
                    if observation.generation != generation:
                        raise PluginRuntimeError("generationChanged")
                    deadline = (
                        self.clock() + (5000 - observation.ageMilliseconds) / 1000
                    )
                    previous = observations.get(key)
                    if (
                        previous
                        and observation.generation == previous[0].generation
                        and observation.sequence < previous[0].sequence
                    ):
                        logger.warning(
                            "Execution observation sequence rejected: package=%s generation=%s previousSequence=%s sequence=%s previousState=%s state=%s",
                            observation.resource.identity.packageId,
                            observation.generation,
                            previous[0].sequence,
                            observation.sequence,
                            previous[0].state,
                            observation.state,
                        )
                        raise PluginRuntimeError("staleExecutionObservation")
                    if (
                        previous
                        and observation.generation == previous[0].generation
                        and observation.sequence == previous[0].sequence
                    ):
                        # The Host can withdraw a sampled frame after ageing or
                        # losing its transport proof, without inventing a Connector
                        # sequence. Only a newer frame can restore execution proof.
                        if (
                            observation.state != previous[0].state
                            and observation.state != "unverifiable"
                        ):
                            logger.warning(
                                "Execution observation state rejected: package=%s generation=%s sequence=%s previousState=%s state=%s",
                                observation.resource.identity.packageId,
                                observation.generation,
                                observation.sequence,
                                previous[0].state,
                                observation.state,
                            )
                            raise PluginRuntimeError("staleExecutionObservation")
                        deadline = min(previous[1], deadline)
                    observations[key] = (observation, deadline)
                for package in missing:
                    preview = self._publications[package]
                    resource = self.resource(preview.publication)
                    key = self.resource_key(resource)
                    grant = self._maintenance.get(key)
                    if grant is None:
                        # Desired configuration and credential revisions can differ from the exact
                        # live resource being retired. The sole same-identity grant
                        # still owns removal; metadata is never a running resource.
                        grants = [
                            (old_key, candidate)
                            for old_key, candidate in self._maintenance.items()
                            if candidate[0].resource.model_dump(
                                exclude={"configurationRevision", "secretRevision"}
                            )
                            == resource.model_dump(
                                exclude={"configurationRevision", "secretRevision"}
                            )
                            and candidate[0].resource.configurationRevision
                            <= resource.configurationRevision
                            and candidate[0].resource.secretRevision
                            <= resource.secretRevision
                        ]
                        if len(grants) == 1:
                            key, grant = grants[0]
                    referenced = any(
                        any(
                            entry.descriptor.identity == resource.identity
                            for entry in entries
                        )
                        for _, entries in self._scopes.values()
                    ) or any(
                        asset.identity == resource.identity
                        for assets in self._scope_assets.values()
                        for asset in assets
                    )
                    if (
                        not grant
                        or grant[1] != self.host_generation
                        or grant[0].action not in {"uninstall", "purge"}
                        or referenced
                        or not self._resource_idle(key, observations)
                        or any(
                            not self._resource_idle(old_key, observations)
                            for old_key, entry in self._known.items()
                            if entry.descriptor.identity == resource.identity
                        )
                    ):
                        raise PluginRuntimeError("incompleteInstallationInventory")
                    removals[key] = grant
            for descriptor in snapshot.connectors:
                old = self._attachments.get(descriptor.connectorInstanceId)
                if isinstance(snapshot, HostSnapshotV2) and same_host and old is None:
                    old = self._known.get(self.resource_key(self.resource(descriptor)))
                highest = self._highest_generation.get(
                    descriptor.connectorInstanceId, 0
                )
                if descriptor.generation <= highest and not (
                    same_host
                    and old
                    and not old.revoked
                    and not old.draining
                    and self.same_transport(descriptor, old.descriptor)
                    and (
                        self.clock() < self.expires_at
                        or (
                            isinstance(snapshot, HostSnapshotV2)
                            and self.resource(descriptor)
                            == self.resource(old.descriptor)
                        )
                    )
                ):
                    raise PluginRuntimeError("generationChanged")
            next_entries = {}
            for descriptor in snapshot.connectors:
                old = self._attachments.get(descriptor.connectorInstanceId)
                if isinstance(snapshot, HostSnapshotV2) and same_host and old is None:
                    old = self._known.get(self.resource_key(self.resource(descriptor)))
                reconnect = (
                    isinstance(descriptor, ConnectorDescriptorV2)
                    and old
                    and isinstance(old.descriptor, ConnectorDescriptorV2)
                    and self.resource(old.descriptor) == self.resource(descriptor)
                )
                if (
                    same_host
                    and old
                    and (old.descriptor == descriptor or reconnect)
                    and not old.draining
                ):
                    if old.descriptor != descriptor:
                        old.descriptor = descriptor
                        old.status = "attaching"
                        old.catalog = None
                    next_entries[descriptor.connectorInstanceId] = old
                else:
                    next_entries[descriptor.connectorInstanceId] = Attachment(
                        descriptor, snapshot.hostGeneration
                    )
                self._highest_generation[descriptor.connectorInstanceId] = (
                    descriptor.generation
                )
            for identity, old in self._attachments.items():
                if next_entries.get(identity) is not old:
                    retained = any(
                        old in entries for _, entries in self._scopes.values()
                    )
                    if not (same_host and retained and identity not in next_entries):
                        old.revoked = True
            if not same_host and self.host_generation is not None:
                for _, entries in self._scopes.values():
                    for entry in entries:
                        entry.revoked = True
                self._retired_hosts.add(self.host_generation)
                self._abandoned_snapshot_revisions.pop(self.host_generation, None)
            self._attachments = next_entries
            self.host_generation = snapshot.hostGeneration
            self.revision = snapshot.revision
            self.expires_at = self.clock() + 30.0
            if isinstance(snapshot, HostSnapshotV2):
                for package in missing:
                    self._publications.pop(package)
                self._removed_publications.update(removals)
                self._inventory = inventory
                self._observations = observations
                for key, (observation, deadline) in observations.items():
                    required = self._required_observations.get(key, {})
                    if (
                        observation.state == "idle"
                        and self.clock() < deadline
                        and observation.sequence
                        > required.get(observation.generation, observation.sequence)
                    ):
                        required.pop(observation.generation, None)
                for entry in next_entries.values():
                    key = self.resource_key(self.resource(entry.descriptor))
                    self._known[key] = entry
                    if key in inventory:
                        self._known_publications[key] = self._publications[
                            entry.descriptor.identity.packageId
                        ].publication
            else:
                self._inventory = None
            self._snapshot_receipt = receipt

    async def require_snapshot_receipt(self, snapshot: HostSnapshotV2):
        """Acknowledge a commit or atomically abandon its still-uncommitted PUT."""
        receipt = self._snapshot_digest(snapshot)
        async with self.lock:
            if snapshot.hostGeneration in self._retired_hosts:
                raise PluginRuntimeError("hostRevoked")
            if (
                snapshot.hostGeneration != self.host_generation
                or snapshot.revision > self.revision
            ):
                host = snapshot.hostGeneration
                if (
                    host not in self._abandoned_snapshot_revisions
                    and len(self._abandoned_snapshot_revisions)
                    >= _MAX_PENDING_SNAPSHOT_HOSTS
                ):
                    raise PluginRuntimeError("snapshotReceiptUnavailable")
                self._abandoned_snapshot_revisions[host] = max(
                    snapshot.revision, self._abandoned_snapshot_revisions.get(host, 0)
                )
                raise PluginRuntimeError("snapshotNotAccepted")
            if snapshot.revision != self.revision or receipt != self._snapshot_receipt:
                raise PluginRuntimeError("staleRevision")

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
            candidates = [*self._attachments.values(), *self._known.values()]
            for _, retained in self._scopes.values():
                candidates.extend(retained)
            entries = {
                id(entry): entry
                for entry in candidates
                if entry.host_generation == self.host_generation
                and entry.descriptor.connectorInstanceId == connector_id
                and entry.descriptor.generation == generation
            }
            if not entries:
                raise PluginRuntimeError("generationChanged")
            for entry in entries.values():
                entry.draining = True
            return sum(entry.in_flight for entry in entries.values())

    async def eligible(self) -> tuple[ConnectorDescriptorV1, ...]:
        async with self.lock:
            if self.clock() >= self.expires_at:
                return ()
            return tuple(
                e.descriptor
                for e in self._attachments.values()
                if e.status == "attached"
                and not e.draining
                and not e.revoked
                and (
                    not isinstance(e.descriptor, ConnectorDescriptorV2)
                    or (
                        self.resource_key(self.resource(e.descriptor))
                        in (self._inventory or {})
                        and self._inventory[
                            self.resource_key(self.resource(e.descriptor))
                        ].enabled
                        and not self._maintained(e.descriptor)
                    )
                )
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
            if isinstance(descriptor, ConnectorDescriptorV2) and self._maintained(
                descriptor
            ):
                raise PluginRuntimeError("resourceInMaintenance")
            if (
                isinstance(descriptor, ConnectorDescriptorV2)
                and self.resource_key(self.resource(descriptor))
                in self._blocked_resources
            ):
                raise PluginRuntimeError("resourceNotReady")
            entry.in_flight += 1
        try:
            yield
            async with self.lock:
                if entry.revoked or self.clock() >= self.expires_at:
                    raise PluginRuntimeError("resultUnknown")
        finally:
            async with self.lock:
                entry.in_flight -= 1
