from __future__ import annotations

import asyncio
import os
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass, field, replace
from uuid import UUID, uuid4
from types import MappingProxyType
from collections.abc import Mapping

from langgraph_sdk import get_client

from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.plugin_runtime.composition import get_plugin_runtime_composition
from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.execution_gate import wrap_plugin_tool
from app.agent.plugin_runtime.preferences import (
    PluginPreferences,
    PublicPluginPreferenceStoreAdapter,
)
from app.agent.plugin_runtime.registry import PluginRuntimeError
from app.workspace_runtime.environment import load_permission_profile_control_environment
from app.agent.params.skills.registry import get_skill_runtime_registry, SkillSourceV2
from app.agent.plugin_runtime.types import (
    ConnectorDescriptorV2, VerifiedToolPreviewV1, PluginResourceReferenceV2,
)
from app.agent.plugin_runtime.preferences import StablePreferenceSnapshot

PLUGIN_SCOPE_KEY = "plugin_scope_ref"
PLUGIN_ADMISSION_KEY = "plugin_admission_ref"


@asynccontextmanager
async def capture_registry_inputs(composition, thread_id, logical_run_id, *, scope_ref):
    """Read official preferences, then atomically pin exactly that validated view."""
    registry = composition.registry
    plugins = []
    configurations = []
    async with composition.writer_lock:
        host, revision, previews = await registry.capture_candidates()
        if previews:
            async with public_preferences() as preferences:
                for preview in previews:
                    publication = preview.publication
                    resource = registry.resource(publication)
                    selection = await preferences.read(publication.identity, preview)
                    configurations.append(FrozenPluginConfiguration.capture(preview, selection))
                    if publication.configuration.pendingApply or publication.configuration.effectiveResourceRevision != resource.resourceRevision:
                        continue
                    if not any(tool.permission != "disabled" for tool in selection.tools):
                        continue
                    if any(slot.requiredForEngineering and not slot.configured for slot in publication.configuration.secretSlots):
                        continue
                    try:
                        descriptor = await registry.resource_connection(resource)
                    except PluginRuntimeError as error:
                        if error.category != "resourceNotReady":
                            raise
                        continue
                    plugins.append(CapturedPluginInput(preview, descriptor, selection))
        sources = await asyncio.to_thread(lambda: get_skill_runtime_registry().plugin_sources(previews))
        await registry.pin_inputs(thread_id, scope_ref, host, revision, plugins, expected_previews=previews)
    try:
        yield CapturedScopeInputs(tuple(plugins), tuple(configurations), sources)
    finally:
        await _finish_cleanup(asyncio.create_task(registry.release_scope(scope_ref)))


def _freeze(value):
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(child) for key, child in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(child) for child in value)
    return value


@dataclass(frozen=True, slots=True)
class FrozenPluginConfiguration:
    """Detached ordinary authority; contains neither credential nor client."""

    _publication: VerifiedToolPreviewV1 = field(repr=False)
    _selection: bytes = field(repr=False)

    @classmethod
    def capture(cls, preview, selection):
        preview = VerifiedToolPreviewV1(preview.publication)
        selection = StablePreferenceSnapshot.model_validate_json(selection.model_dump_json())
        publication = preview.publication
        declarations = {tool.name: tool.semanticFingerprint for tool in publication.tools}
        if (selection.identity != publication.identity
                or len(selection.tools) != len(declarations)
                or {item.nativeToolName: item.semanticFingerprint for item in selection.tools} != declarations):
            raise PluginRuntimeError("invalidPreferenceScope")
        return cls(preview, selection.model_dump_json().encode("utf-8"))

    @property
    def values(self) -> Mapping:
        return _freeze(self._publication.publication.configuration.values)

    @property
    def configuration_revision(self):
        return self._publication.publication.configurationRevision

    @property
    def resource(self):
        value = self._publication.publication
        return PluginResourceReferenceV2.model_validate(value.model_dump(include=set(PluginResourceReferenceV2.model_fields)))

    @property
    def selection(self):
        return StablePreferenceSnapshot.model_validate_json(self._selection)


@dataclass(frozen=True, slots=True)
class CapturedPluginInput:
    preview: VerifiedToolPreviewV1
    descriptor: ConnectorDescriptorV2 = field(repr=False)
    preferences: StablePreferenceSnapshot


@dataclass(frozen=True, slots=True)
class CapturedScopeInputs:
    """Internal adapter result under its acquisition context, not public schema.

    The adapter pins matching actual resources until context exit. No MCP client,
    cancel scope or registry lock may remain open across its yield. A missing
    desired resource never substitutes an older callable; ordinary settings
    may still freeze without one. Empty plugins is an authoritative empty
    callable selection. The existing logical scope owns this adapter.
    """

    plugins: tuple[CapturedPluginInput, ...]
    configurations: tuple[FrozenPluginConfiguration, ...] = ()
    skill_sources: tuple[SkillSourceV2, ...] | None = None


@dataclass(frozen=True, slots=True)
class LogicalPluginScope:
    reference: str
    thread_id: UUID
    logical_run_id: UUID
    configurations: tuple[FrozenPluginConfiguration, ...]
    # Empty-scope catalog only. Plugin callables live in borrow_logical_catalog's
    # physical task; signed identity/selection authority lives in configurations.
    catalog: PluginToolCatalog
    skills: object = field(repr=False)
    _resources: AsyncExitStack = field(repr=False, compare=False)
    _plugins: tuple[CapturedPluginInput, ...] = field(default=(), repr=False)
    permission_profile: object | None = field(default=None, repr=False)
    web_access_enabled: bool = False
    _cleanup_lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False, compare=False)


async def capture_logical_scope(
    thread_id: UUID, logical_run_id: UUID, *, web_access_enabled: bool = False
) -> LogicalPluginScope:
    if type(web_access_enabled) is not bool:
        raise ValueError("INVALID_RUNTIME_CONTEXT")
    composition = get_plugin_runtime_composition()

    def existing_scope():
        return next(
            (scope for scope in composition.logical_scopes.values()
             if scope.thread_id == thread_id and scope.logical_run_id == logical_run_id),
            None,
        )

    existing = existing_scope()
    if existing is not None:
        await composition.registry.require_open_scope(existing.reference)
        return existing
    adapter = composition.capture_scope_inputs
    if adapter is None:
        raise PluginRuntimeError("scopePreparationUnavailable")
    stack = AsyncExitStack()
    reference = "ps_" + uuid4().hex
    skills = None
    frozen = []
    plugins = ()
    try:
        inputs = await stack.enter_async_context(adapter(thread_id, logical_run_id, scope_ref=reference))
        if not isinstance(inputs, CapturedScopeInputs):
            raise PluginRuntimeError("scopePreparationUnavailable")
        frozen = list(inputs.configurations)
        callable_configurations = []
        for plugin in inputs.plugins:
            configuration = FrozenPluginConfiguration.capture(plugin.preview, plugin.preferences)
            descriptor = plugin.descriptor.model_copy(deep=True)
            resource = PluginResourceReferenceV2.model_validate(descriptor.model_dump(include=set(PluginResourceReferenceV2.model_fields)))
            if resource != configuration.resource:
                raise PluginRuntimeError("resourceNotReady")
            if configuration._publication.publication.configuration.effectiveResourceRevision != resource.resourceRevision:
                raise PluginRuntimeError("resourceNotReady")
            if descriptor.ordinaryConfiguration != plugin.preview.publication.configuration.values:
                raise PluginRuntimeError("publicationConfigurationMismatch")
            callable_configurations.append(configuration)
            if not inputs.configurations:
                frozen.append(configuration)
        snapshot = asyncio.create_task(asyncio.to_thread(lambda: (
            get_skill_runtime_registry().make_run_snapshot() if inputs.skill_sources is None
            else get_skill_runtime_registry().make_run_snapshot(inputs.skill_sources))))
        try:
            skills = await asyncio.shield(snapshot)
        except asyncio.CancelledError:
            # The worker cannot be cancelled. Retain its result so its newly
            # created directory is closed before releasing the resource pins.
            try:
                skills = await _finish_cleanup(snapshot)
            except Exception as error:
                skills = getattr(error, "snapshot", None)
            raise
        plugins = tuple(CapturedPluginInput(configuration._publication, plugin.descriptor.model_copy(deep=True),
            configuration.selection) for plugin, configuration in zip(inputs.plugins, callable_configurations, strict=True))
        scope = LogicalPluginScope(reference, thread_id, logical_run_id, tuple(frozen), PluginToolCatalog(), skills, stack, plugins,
            web_access_enabled=web_access_enabled)
        # A concurrent capture may have completed while resources were acquired.
        # Keep its first admitted intent and close this still-owned candidate.
        existing = existing_scope()
        composition.logical_scopes[reference] = scope
        if existing is not None:
            await composition.registry.require_open_scope(existing.reference)

            async def close_duplicate():
                await composition.registry.close_scope(reference)
                await _release_scope_resources(scope)

            cleanup = asyncio.create_task(close_duplicate())
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError:
                await _finish_cleanup(cleanup)
                # Cleanup finished; the outer cancellation path must not close
                # the same skills snapshot a second time.
                skills = None
                raise
            return existing
        return scope
    except BaseException as error:
        skills = skills or getattr(error, "snapshot", None)
        if skills is not None:
            retained = LogicalPluginScope(reference, thread_id, logical_run_id, tuple(frozen), PluginToolCatalog(), skills, stack, plugins,
                web_access_enabled=web_access_enabled)
            # Publish the owner before the first cleanup await, including lock
            # acquisition. Repeated cancellation cannot orphan its exact path.
            composition.logical_scopes[reference] = retained
            async def cleanup_candidate():
                await composition.registry.close_scope(reference)
                await _release_scope_resources(retained)
            await _finish_cleanup(asyncio.create_task(cleanup_candidate()))
        else:
            await _finish_cleanup(asyncio.create_task(stack.aclose()))
        raise


async def _finish_cleanup(task):
    """Finish already-owned cleanup even if admission is cancelled again."""
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            continue
    return task.result()


async def _close_skills(skills):
    await asyncio.to_thread(skills.close)


def resolve_logical_scope(scope_ref: str, thread_id: UUID) -> LogicalPluginScope:
    scope = get_plugin_runtime_composition().logical_scopes.get(scope_ref)
    if scope is None or scope.thread_id != thread_id:
        raise PluginRuntimeError("scopeUnavailable")
    return scope


async def release_logical_scope(scope_ref: str, thread_id: UUID):
    scope = resolve_logical_scope(scope_ref, thread_id)
    await get_plugin_runtime_composition().registry.close_scope(scope_ref)
    await _finish_cleanup(asyncio.create_task(_release_scope_resources(scope)))


async def _release_scope_resources(scope):
    composition = get_plugin_runtime_composition()
    async with scope._cleanup_lock:
        if composition.logical_scopes.get(scope.reference) is not scope:
            return
        await _close_skills(scope.skills)
        await scope._resources.aclose()
        composition.logical_scopes.pop(scope.reference, None)


async def settle_logical_scope(scope_ref: str):
    from app.agent.approval_state import ApprovalStateClient
    composition = get_plugin_runtime_composition()
    scope = composition.logical_scopes.get(scope_ref)
    if scope is None:
        return "unverifiable"
    try:
        if await composition.registry.scope_closing(scope_ref):
            await _finish_cleanup(asyncio.create_task(_release_scope_resources(scope)))
            return "released"
        epoch, admissions = await composition.registry.settlement_boundary(scope_ref)
        environment = load_permission_profile_control_environment(os.environ)
        async with asyncio.timeout(10):
            status, confirmed = await ApprovalStateClient(environment).read_scope_terminal(scope, admissions)
        if status != "terminal":
            return status
        if not await composition.registry.settle_scope(scope_ref, epoch, confirmed, release=False):
            return "unverifiable"
        await _finish_cleanup(asyncio.create_task(_release_scope_resources(scope)))
    except Exception:  # noqa: BLE001 - Unverified SDK/read-back outcomes retain references without leaking peer details.
        return "unverifiable"
    return "released"


async def settle_existing_scopes(thread_id=None):
    composition = get_plugin_runtime_composition()
    for reference, scope in tuple(composition.logical_scopes.items()):
        if thread_id is None or scope.thread_id == thread_id:
            await settle_logical_scope(reference)


@asynccontextmanager
async def borrow_logical_catalog(scope: LogicalPluginScope):
    """Physical MCP lifespan, using only captured identities and selections.

    Resource pins belong to the logical scope. MCP client contexts must enter
    and exit in this factory's task, never an earlier admission task.
    """
    entries = {}
    await get_plugin_runtime_composition().registry.require_open_scope(scope.reference)
    async with AsyncExitStack() as clients:
        configurations = {item.resource.model_dump_json(): item for item in scope.configurations}
        for plugin in scope._plugins:
            configuration = configurations[PluginResourceReferenceV2.model_validate(
                plugin.descriptor.model_dump(include=set(PluginResourceReferenceV2.model_fields))).model_dump_json()]
            descriptor = await get_plugin_runtime_composition().registry.resource_connection(configuration.resource)
            try:
                async with asyncio.timeout(10):
                    discovered = await clients.enter_async_context(discover_connector(
                        descriptor, expected_digest=configuration.resource.toolCatalogDigest, cache_mode="use"))
            except PluginRuntimeError:
                raise
            except Exception:
                raise PluginRuntimeError("connectorUnavailable") from None
            selected = configuration.selection
            choices = {choice.nativeToolName: choice for choice in selected.tools}
            for name, entry in discovered.catalog.tools_by_adapter_name.items():
                choice = choices[entry.native_tool_name]
                if choice.permission == "disabled":
                    continue
                if name in entries:
                    raise PluginRuntimeError("toolAliasCollision")
                entries[name] = replace(entry, preference_revision=selected.revision,
                    approval_preference="always_allow" if choice.permission == "allow" else "ask",
                    tool=wrap_plugin_tool(entry.tool, descriptor=descriptor, native_name=entry.native_tool_name,
                        registry=get_plugin_runtime_composition().registry, frozen_selection=choice, scope_ref=scope.reference))
        yield PluginToolCatalog(entries) if scope._plugins else scope.catalog


@asynccontextmanager
async def public_preferences():
    environment = load_permission_profile_control_environment(os.environ)
    headers = {
        "authorization": "Bearer "
        + environment.agent_server_runtime_token.get_secret_value()
    }
    async with get_client(url=environment.agent_server_url, headers=headers) as client:
        yield PluginPreferences(
            PublicPluginPreferenceStoreAdapter(client),
            get_plugin_runtime_composition().writer_lock,
        )


@asynccontextmanager
async def plugin_run_scope(
    *, composition=None, preferences=None, discover=discover_connector
):
    composition = composition or get_plugin_runtime_composition()
    eligible = await composition.registry.eligible()
    if not eligible:
        yield PluginToolCatalog()
        return
    async with AsyncExitStack() as stack:
        if preferences is None:
            preferences = await stack.enter_async_context(public_preferences())
        entries = {}
        for descriptor in eligible:
            connector_stack = AsyncExitStack()
            connector_entries = {}
            try:
                async with asyncio.timeout(10):
                    discovered = await connector_stack.enter_async_context(
                        discover(descriptor, cache_mode="use")
                    )
                names = {
                    entry.native_tool_name
                    for entry in discovered.catalog.tools_by_adapter_name.values()
                }
                selected = await preferences.read(
                    descriptor.connectorInstanceId,
                    names,
                    package_id=descriptor.packageId,
                    generation=descriptor.generation,
                    tool_catalog_digest=discovered.digest,
                )
                for name, entry in discovered.catalog.tools_by_adapter_name.items():
                    choice = selected.selection(entry.native_tool_name)
                    if not choice.enabled:
                        continue
                    if name in entries:
                        raise PluginRuntimeError("toolNameConflict")
                    connector_entries[name] = replace(
                        entry,
                        preference_revision=selected.revision,
                        approval_preference=choice.approval,
                        tool=wrap_plugin_tool(
                            entry.tool,
                            descriptor=descriptor,
                            native_name=entry.native_tool_name,
                            preference_revision=selected.revision,
                            registry=composition.registry,
                            preferences=preferences,
                        ),
                    )
            except Exception as error:
                await connector_stack.aclose()
                await composition.registry.invalidate(
                    descriptor,
                    error.category
                    if isinstance(error, PluginRuntimeError)
                    else "connectorUnavailable",
                )
                continue
            except BaseException:
                await connector_stack.aclose()
                raise
            entries.update(connector_entries)
            stack.push_async_callback(connector_stack.aclose)
        yield PluginToolCatalog(entries)
