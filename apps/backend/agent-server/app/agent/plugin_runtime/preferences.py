from __future__ import annotations

import asyncio
import re
from contextlib import AsyncExitStack
from typing import Annotated, Any, Literal

from pydantic import Field

from app.agent.plugin_runtime.registry import PluginRuntimeError
from app.agent.plugin_runtime.types import (
    Digest,
    ExactModel,
    Revision,
    ToolPreferenceV1,
    ToolPreferenceV2,
    PluginIdentityV2,
    PreferenceResponseV2,
    VerifiedToolPreviewV1,
    SOURCE_IDENTITY,
)

PREFERENCE_NAMESPACE = ("plugin-runtime", "tool-preferences")
RHINO_DEFAULT_DISABLED_TOOLS = frozenset(
    {
        "run_command",
        "execute_rhinoscript_python_code",
        "execute_rhinocommon_csharp_code",
    }
)


def stable_preference_key(identity: PluginIdentityV2) -> str:
    return identity.sourceIdentity + ":" + identity.packageId


def is_stable_preference_key(key: object) -> bool:
    return (
        isinstance(key, str)
        and re.fullmatch(
            re.escape(SOURCE_IDENTITY) + r":[a-z][a-z0-9]*(?:-[a-z0-9]+)*", key
        )
        is not None
        and len(key) <= len(SOURCE_IDENTITY) + 1 + 64
    )


class StablePreferenceSnapshot(PreferenceResponseV2):
    def selection(self, native_name: str) -> ToolPreferenceV2:
        for item in self.tools:
            if item.nativeToolName == native_name:
                return item
        raise PluginRuntimeError("unknownTool")


class PreferenceSnapshot(ExactModel):
    schemaVersion: Literal[1] = 1
    revision: Revision = 1
    packageId: Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")] | None = None
    generation: Revision | None = None
    toolCatalogDigest: Digest | None = None
    tools: list[ToolPreferenceV1] = Field(default_factory=list, max_length=1024)

    def selection(self, native_name: str) -> ToolPreferenceV1:
        for item in self.tools:
            if item.nativeToolName == native_name:
                return item
        raise PluginRuntimeError("unknownTool")


class PublicPluginPreferenceStoreAdapter:
    """The official SDK Store is the sole durable preference owner."""

    def __init__(self, client: Any):
        self.client = client

    async def get(self, connector_id: str) -> PreferenceSnapshot:
        if not re.fullmatch(r"ci_[0-9a-f]{32}", connector_id):
            raise PluginRuntimeError("invalidConnectorId")
        try:
            item = await self.client.store.get_item(PREFERENCE_NAMESPACE, connector_id)
            if item is None:
                return PreferenceSnapshot()
            if not isinstance(item, dict) or "value" not in item:
                raise ValueError("invalidStoreItem")
            result = PreferenceSnapshot.model_validate(item["value"])
            if len({tool.nativeToolName for tool in result.tools}) != len(result.tools):
                raise ValueError("duplicateToolPreference")
            return result
        except Exception:
            raise PluginRuntimeError("preferencesUnavailable") from None

    async def put(self, connector_id: str, snapshot: PreferenceSnapshot):
        try:
            await self.client.store.put_item(
                PREFERENCE_NAMESPACE, connector_id, snapshot.model_dump(), index=False
            )
        except Exception:
            raise PluginRuntimeError("preferencesUnavailable") from None

    async def get_stable(self, identity: PluginIdentityV2) -> StablePreferenceSnapshot:
        key = stable_preference_key(identity)
        if not is_stable_preference_key(key):
            raise PluginRuntimeError("invalidPreferenceScope")
        try:
            item = await self.client.store.get_item(PREFERENCE_NAMESPACE, key)
            if item is None:
                return StablePreferenceSnapshot(identity=identity, revision=1, tools=[])
            result = StablePreferenceSnapshot.model_validate(item["value"])
            if result.identity != identity or len(
                {tool.nativeToolName for tool in result.tools}
            ) != len(result.tools):
                raise ValueError("invalidPreferenceScope")
            return result
        except Exception:  # noqa: BLE001 - SDK/schema errors cross a sanitized boundary.
            raise PluginRuntimeError("preferencesUnavailable") from None

    async def put_stable(self, snapshot: StablePreferenceSnapshot):
        key = stable_preference_key(snapshot.identity)
        if not is_stable_preference_key(key):
            raise PluginRuntimeError("invalidPreferenceScope")
        try:
            await self.client.store.put_item(
                PREFERENCE_NAMESPACE, key, snapshot.model_dump(mode="json"), index=False
            )
        except Exception:  # noqa: BLE001 - SDK write errors must not leak private details.
            # The caller must read the authority; never retry an uncertain write.
            raise PluginRuntimeError("preferencesUnavailable") from None


class PluginPreferences:
    def __init__(
        self, store: PublicPluginPreferenceStoreAdapter, writer_lock: asyncio.Lock
    ):
        self.store = store
        self.writer_lock = writer_lock

    @staticmethod
    def _validate_scope(
        package_id: str | None,
        generation: int | None,
        tool_catalog_digest: str | None,
    ) -> None:
        values = (package_id, generation, tool_catalog_digest)
        if any(value is not None for value in values) and not all(
            value is not None for value in values
        ):
            raise PluginRuntimeError("invalidPreferenceScope")

    @staticmethod
    def _matches_scope(
        stored: PreferenceSnapshot,
        package_id: str | None,
        generation: int | None,
        tool_catalog_digest: str | None,
    ) -> bool:
        if package_id is None:
            return True
        return (
            stored.packageId == package_id
            and stored.generation == generation
            and stored.toolCatalogDigest == tool_catalog_digest
        )

    @staticmethod
    def _default(package_id: str | None, native_name: str) -> ToolPreferenceV1:
        disabled = (
            package_id == "rhino" and native_name in RHINO_DEFAULT_DISABLED_TOOLS
        )
        return ToolPreferenceV1(
            nativeToolName=native_name,
            enabled=not disabled,
            approval="ask",
        )

    async def _read_legacy(
        self,
        connector_id: str,
        native_names: set[str],
        *,
        package_id: str | None = None,
        generation: int | None = None,
        tool_catalog_digest: str | None = None,
    ) -> PreferenceSnapshot:
        self._validate_scope(package_id, generation, tool_catalog_digest)
        stored = await self.store.get(connector_id)
        scope_matches = self._matches_scope(
            stored, package_id, generation, tool_catalog_digest
        )
        existing = (
            {item.nativeToolName: item for item in stored.tools} if scope_matches else {}
        )
        return PreferenceSnapshot(
            revision=stored.revision,
            packageId=package_id if package_id is not None else stored.packageId,
            generation=generation if package_id is not None else stored.generation,
            toolCatalogDigest=(
                tool_catalog_digest
                if package_id is not None
                else stored.toolCatalogDigest
            ),
            tools=[
                existing.get(
                    name,
                    self._default(package_id, name),
                )
                for name in sorted(native_names)
            ],
        )

    async def _update_legacy(
        self,
        connector_id: str,
        native_names: set[str],
        expected_revision: int,
        changes: list[ToolPreferenceV1],
        *,
        boundary=None,
        package_id: str | None = None,
        generation: int | None = None,
        tool_catalog_digest: str | None = None,
    ) -> PreferenceSnapshot:
        self._validate_scope(package_id, generation, tool_catalog_digest)
        async with self.writer_lock, AsyncExitStack() as stack:
            if boundary is not None:
                await stack.enter_async_context(boundary)
            stored = await self.store.get(connector_id)
            if stored.revision != expected_revision:
                raise PluginRuntimeError("preferenceConflict")
            if any(item.nativeToolName not in native_names for item in changes):
                raise PluginRuntimeError("unknownTool")
            scope_matches = self._matches_scope(
                stored, package_id, generation, tool_catalog_digest
            )
            merged = (
                {item.nativeToolName: item for item in stored.tools}
                if scope_matches
                else {}
            )
            merged.update({item.nativeToolName: item for item in changes})
            current_package = (
                package_id if package_id is not None else stored.packageId
            )
            current_generation = (
                generation if package_id is not None else stored.generation
            )
            current_digest = (
                tool_catalog_digest
                if package_id is not None
                else stored.toolCatalogDigest
            )
            await self.store.put(
                connector_id,
                PreferenceSnapshot(
                    revision=stored.revision + 1,
                    packageId=current_package,
                    generation=current_generation,
                    toolCatalogDigest=current_digest,
                    tools=[merged[name] for name in sorted(merged)],
                ),
            )
            return await self.read(
                connector_id,
                native_names,
                package_id=current_package,
                generation=current_generation,
                tool_catalog_digest=current_digest,
            )

    def _reconcile(self, identity, catalog, stored):
        publication = catalog.publication
        if publication.identity != identity:
            raise PluginRuntimeError("invalidPreferenceScope")
        existing = {item.nativeToolName: item for item in stored.tools}
        tools = []
        for declaration in sorted(publication.tools, key=lambda tool: tool.name):
            previous = existing.get(declaration.name)
            if (
                previous is not None
                and previous.semanticFingerprint == declaration.semanticFingerprint
            ):
                tools.append(previous)
                continue
            # Publication hints do not constitute reviewed risk evidence. This
            # business default is the sole seam for future audited risk binding.
            permission = (
                "disabled"
                if identity.packageId == "rhino"
                and declaration.name in RHINO_DEFAULT_DISABLED_TOOLS
                else "ask"
            )
            tools.append(
                ToolPreferenceV2(
                    nativeToolName=declaration.name,
                    semanticFingerprint=declaration.semanticFingerprint,
                    permission=permission,
                )
            )
        return StablePreferenceSnapshot(
            identity=identity, revision=stored.revision, tools=tools
        )

    async def read(self, identity, catalog, **legacy_scope):
        if not isinstance(identity, PluginIdentityV2):
            return await self._read_legacy(identity, catalog, **legacy_scope)
        if not isinstance(catalog, VerifiedToolPreviewV1) or legacy_scope:
            raise PluginRuntimeError("invalidPreferenceScope")
        return self._reconcile(identity, catalog, await self.store.get_stable(identity))

    async def update(
        self,
        identity,
        catalog,
        expected_revision,
        changes,
        *,
        boundary=None,
        **legacy_scope,
    ):
        if not isinstance(identity, PluginIdentityV2):
            return await self._update_legacy(
                identity,
                catalog,
                expected_revision,
                changes,
                boundary=boundary,
                **legacy_scope,
            )
        if not isinstance(catalog, VerifiedToolPreviewV1) or legacy_scope:
            raise PluginRuntimeError("invalidPreferenceScope")
        async with self.writer_lock, AsyncExitStack() as stack:
            if boundary is not None:
                await stack.enter_async_context(boundary)
            current = await self.read(identity, catalog)
            if current.revision != expected_revision:
                raise PluginRuntimeError("preferenceConflict")
            merged = {item.nativeToolName: item for item in current.tools}
            if len({item.nativeToolName for item in changes}) != len(changes):
                raise PluginRuntimeError("duplicateToolPreference")
            for item in changes:
                if (
                    not isinstance(item, ToolPreferenceV2)
                    or item.nativeToolName not in merged
                ):
                    raise PluginRuntimeError("unknownTool")
                if (
                    item.semanticFingerprint
                    != merged[item.nativeToolName].semanticFingerprint
                ):
                    raise PluginRuntimeError("semanticFingerprintMismatch")
                merged[item.nativeToolName] = item
            candidate = StablePreferenceSnapshot(
                identity=identity,
                revision=current.revision + 1,
                tools=[merged[name] for name in sorted(merged)],
            )
            await self.store.put_stable(candidate)
            observed = await self.store.get_stable(identity)
            if observed != candidate:
                raise PluginRuntimeError("preferencesUnavailable")
            return observed
