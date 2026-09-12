from __future__ import annotations

import asyncio
import re
from contextlib import AsyncExitStack
from typing import Any, Literal

from pydantic import Field

from app.agent.plugin_runtime.registry import PluginRuntimeError
from app.agent.plugin_runtime.types import ExactModel, Revision, ToolPreferenceV1

PREFERENCE_NAMESPACE = ("plugin-runtime", "tool-preferences")


class PreferenceSnapshot(ExactModel):
    schemaVersion: Literal[1] = 1
    revision: Revision = 1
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


class PluginPreferences:
    def __init__(
        self, store: PublicPluginPreferenceStoreAdapter, writer_lock: asyncio.Lock
    ):
        self.store = store
        self.writer_lock = writer_lock

    async def read(
        self, connector_id: str, native_names: set[str]
    ) -> PreferenceSnapshot:
        stored = await self.store.get(connector_id)
        existing = {item.nativeToolName: item for item in stored.tools}
        return PreferenceSnapshot(
            revision=stored.revision,
            tools=[
                existing.get(
                    name,
                    ToolPreferenceV1(nativeToolName=name, enabled=True, approval="ask"),
                )
                for name in sorted(native_names)
            ],
        )

    async def update(
        self,
        connector_id: str,
        native_names: set[str],
        expected_revision: int,
        changes: list[ToolPreferenceV1],
        *,
        boundary=None,
    ) -> PreferenceSnapshot:
        async with self.writer_lock, AsyncExitStack() as stack:
            if boundary is not None:
                await stack.enter_async_context(boundary)
            stored = await self.store.get(connector_id)
            if stored.revision != expected_revision:
                raise PluginRuntimeError("preferenceConflict")
            if any(item.nativeToolName not in native_names for item in changes):
                raise PluginRuntimeError("unknownTool")
            merged = {item.nativeToolName: item for item in stored.tools}
            merged.update({item.nativeToolName: item for item in changes})
            await self.store.put(
                connector_id,
                PreferenceSnapshot(
                    revision=stored.revision + 1,
                    tools=[merged[name] for name in sorted(merged)],
                ),
            )
            return await self.read(connector_id, native_names)
