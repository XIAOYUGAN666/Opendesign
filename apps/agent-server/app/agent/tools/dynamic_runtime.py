from __future__ import annotations

import asyncio
import inspect
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from threading import RLock
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.governance.capability_detection import RequiredCapability
from app.agent.policy.models import HarnessPolicy
from app.agent.tools.inventory import ToolInventory, ToolInventoryItem
from app.agent.tools.runtime_state import ToolRuntime, ToolRuntimeState


class DynamicRuntimeProvider(BaseModel):
    providerId: str
    endpoint: str
    sessionMode: Literal["stateful", "stateless"] = "stateful"
    runtimeRevision: int = 0

    @property
    def cache_key(self) -> tuple[str, str, int]:
        return (self.providerId, self.endpoint, self.runtimeRevision)


class DynamicToolRecord(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    tool: Any
    item: ToolInventoryItem

    @property
    def name(self) -> str:
        return self.item.name


class DynamicToolDiscovery(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    records: list[DynamicToolRecord] = Field(default_factory=list)
    hiddenToolsWithReasons: list[dict[str, str]] = Field(default_factory=list)

    @property
    def tools(self) -> list[Any]:
        return [record.tool for record in self.records]

    @property
    def inventory(self) -> ToolInventory:
        return ToolInventory(items=[record.item for record in self.records])

    def by_name(self, name: str) -> DynamicToolRecord | None:
        for record in self.records:
            if record.name == name:
                return record
        return None


@dataclass(frozen=True)
class _RawDynamicTool:
    tool: Any
    provider_id: str | None


class DynamicToolRuntime:
    def __init__(
        self,
        *,
        session_manager: Any,
        provider_resolver: Any | None = None,
    ) -> None:
        self._session_manager = session_manager
        self._provider_resolver = provider_resolver or _providers_from_state
        self._tool_cache: dict[tuple[str, str, int], list[Any]] = {}
        self._sync_locks: dict[tuple[str, str], RLock] = {}
        self._async_locks: dict[tuple[str, str], asyncio.Lock] = {}

    def discover(self, state: dict[str, Any]) -> DynamicToolDiscovery:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(self.adiscover(state))
        raise RuntimeError(
            "Synchronous dynamic tool discovery cannot run inside an active event loop."
        )

    async def adiscover(self, state: dict[str, Any]) -> DynamicToolDiscovery:
        providers = await self._resolve_providers(state)
        providers = _running_providers(state, providers)
        current_keys = {provider.cache_key for provider in providers}
        if not providers:
            if self._tool_cache:
                await self._session_manager.load_runtime_tools([])
            self._tool_cache.clear()
            return DynamicToolDiscovery()

        self._invalidate_stale_provider_cache(providers, current_keys)
        missing = [
            provider for provider in providers if provider.cache_key not in self._tool_cache
        ]
        if missing:
            tools, _failures = await self._session_manager.load_runtime_tools(providers)
            self._store_discovered_tools(providers, tools)

        raw_tools = [
            _RawDynamicTool(tool=tool, provider_id=provider.providerId)
            for provider in providers
            for tool in self._tool_cache.get(provider.cache_key, [])
        ]
        return _build_discovery(state, raw_tools)

    @contextmanager
    def serialized_tool_call(
        self,
        state: dict[str, Any],
        item: ToolInventoryItem,
    ):
        key = (_thread_id(state), item.providerId)
        lock = self._sync_locks.setdefault(key, RLock())
        with lock:
            yield

    @asynccontextmanager
    async def aserialized_tool_call(
        self,
        state: dict[str, Any],
        item: ToolInventoryItem,
    ):
        key = (_thread_id(state), item.providerId)
        lock = self._async_locks.setdefault(key, asyncio.Lock())
        async with lock:
            yield

    async def _resolve_providers(self, state: dict[str, Any]) -> list[DynamicRuntimeProvider]:
        raw = self._provider_resolver(state)
        if inspect.isawaitable(raw):
            raw = await raw
        providers: list[DynamicRuntimeProvider] = []
        for provider in raw or []:
            if isinstance(provider, DynamicRuntimeProvider):
                providers.append(provider)
            elif isinstance(provider, dict):
                providers.append(DynamicRuntimeProvider.model_validate(provider))
        return providers

    def _invalidate_stale_provider_cache(
        self,
        providers: list[DynamicRuntimeProvider],
        current_keys: set[tuple[str, str, int]],
    ) -> None:
        active_provider_ids = {provider.providerId for provider in providers}
        for key in list(self._tool_cache):
            provider_id, _, _ = key
            if provider_id in active_provider_ids and key not in current_keys:
                self._tool_cache.pop(key, None)

    def _store_discovered_tools(
        self,
        providers: list[DynamicRuntimeProvider],
        tools: list[Any],
    ) -> None:
        keys_by_provider = {provider.providerId: provider.cache_key for provider in providers}
        for key in keys_by_provider.values():
            self._tool_cache[key] = []
        fallback_key = next(iter(keys_by_provider.values())) if len(keys_by_provider) == 1 else None
        for tool in tools:
            metadata = _raw_metadata(tool)
            provider_id = _metadata_string(metadata, "providerId", "provider_id")
            key = keys_by_provider.get(provider_id or "")
            if key is None:
                key = fallback_key
            if key is not None:
                self._tool_cache[key].append(tool)


def _providers_from_state(state: dict[str, Any]) -> list[DynamicRuntimeProvider]:
    raw_providers = state.get("dynamicProviders") or state.get("mcpRuntimeProviders") or []
    providers: list[DynamicRuntimeProvider] = []
    for raw in raw_providers:
        if isinstance(raw, DynamicRuntimeProvider):
            providers.append(raw)
        elif isinstance(raw, dict):
            providers.append(DynamicRuntimeProvider.model_validate(raw))
    return providers


def _running_providers(
    state: dict[str, Any],
    providers: list[DynamicRuntimeProvider],
) -> list[DynamicRuntimeProvider]:
    runtime = state.get("toolRuntimeState")
    if not isinstance(runtime, ToolRuntimeState):
        return providers
    running_provider_ids = runtime.running_provider_ids()
    return [
        provider for provider in providers if provider.providerId in running_provider_ids
    ]


def _build_discovery(
    state: dict[str, Any],
    raw_tools: list[_RawDynamicTool],
) -> DynamicToolDiscovery:
    capabilities = state.get("capabilityRegistry")
    runtime = state.get("toolRuntimeState")
    policy = state.get("policy")
    if not isinstance(capabilities, CapabilityRegistry):
        return DynamicToolDiscovery()
    if not isinstance(runtime, ToolRuntimeState):
        return DynamicToolDiscovery()
    if not isinstance(policy, HarnessPolicy):
        return DynamicToolDiscovery()

    records: list[DynamicToolRecord] = []
    hidden: list[dict[str, str]] = []
    for raw in raw_tools:
        item_or_reason = _inventory_item(raw.tool, raw.provider_id)
        name = str(getattr(raw.tool, "name", ""))
        if isinstance(item_or_reason, str):
            hidden.append({"tool_name": name, "reason": item_or_reason})
            continue
        item = item_or_reason
        reason = _hidden_reason(item, capabilities, runtime, policy, state)
        if reason is not None:
            hidden.append({"tool_name": item.name, "reason": reason})
            continue
        records.append(DynamicToolRecord(tool=raw.tool, item=item))
    return DynamicToolDiscovery(records=records, hiddenToolsWithReasons=hidden)


def _inventory_item(tool: Any, fallback_provider_id: str | None) -> ToolInventoryItem | str:
    metadata = _raw_metadata(tool)
    name = str(getattr(tool, "name", ""))
    capability_id = _metadata_string(metadata, "capabilityId", "capability_id")
    provider_id = _metadata_string(metadata, "providerId", "provider_id") or fallback_provider_id
    action = _metadata_string(metadata, "action")
    risks = metadata.get("risks")
    if not name or not capability_id or not provider_id or not action or not isinstance(risks, list):
        return "missing_tool_metadata"
    return ToolInventoryItem(
        name=name,
        capabilityId=capability_id,
        providerId=provider_id,
        action=action,
        risks=[str(risk) for risk in risks],
        execution="mcp",
        schemaKnownAtStartup=False,
        handler=tool,
    )


def _hidden_reason(
    item: ToolInventoryItem,
    capabilities: CapabilityRegistry,
    runtime: ToolRuntimeState,
    policy: HarnessPolicy,
    state: dict[str, Any],
) -> str | None:
    runtime_tool = _runtime_tool(runtime, item)
    if runtime_tool is None:
        return "tool_runtime_missing"
    provider_status = {provider.providerId: provider.status for provider in runtime.providers}
    if not runtime_tool.enabled:
        return "disabled"
    if item.providerId not in runtime.running_provider_ids():
        status = provider_status.get(item.providerId, "unknown")
        if status == "error":
            return "provider_error"
        if status == "stopped":
            return "provider_stopped"
        return "provider_unknown"
    try:
        capability = capabilities.by_id(item.capabilityId)
    except KeyError:
        return "missing_capability_metadata"
    if capability.providerId != item.providerId:
        return "capability_provider_mismatch"
    if capability.domain not in policy.allowedDomains:
        return "policy_blocked"
    if item.action not in policy.allowedActions:
        return "policy_blocked"
    if not set(item.risks).issubset(set(policy.allowedRisks)):
        return "policy_blocked"
    required = state.get("requiredCapabilities", [])
    if required and not _capability_matches_required(capability, required):
        return "capability_not_required"
    return None


def _runtime_tool(runtime: ToolRuntimeState, item: ToolInventoryItem) -> ToolRuntime | None:
    for tool in runtime.tools:
        if (
            tool.toolName == item.name
            and tool.providerId == item.providerId
            and tool.capabilityId == item.capabilityId
        ):
            return tool
    return None


def _capability_matches_required(
    capability: Capability,
    required_capabilities: list[RequiredCapability],
) -> bool:
    for required in required_capabilities:
        domain = (
            required.get("domain")
            if isinstance(required, dict)
            else getattr(required, "domain", None)
        )
        actions = (
            required.get("actions", [])
            if isinstance(required, dict)
            else getattr(required, "actions", [])
        )
        if capability.domain != domain:
            continue
        if set(actions).intersection(set(capability.actions)):
            return True
    return False


def _raw_metadata(tool: Any) -> dict[str, Any]:
    metadata = getattr(tool, "metadata", None)
    return metadata if isinstance(metadata, dict) else {}


def _metadata_string(metadata: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        value = metadata.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _thread_id(state: dict[str, Any]) -> str:
    value = state.get("threadId") or state.get("runId") or "unknown-thread"
    return str(value)
