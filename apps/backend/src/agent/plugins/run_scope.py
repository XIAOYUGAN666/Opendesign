"""Retain one admitted logical Run across same-process approval resumes."""

import asyncio
import os
import re
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace
from uuid import UUID, uuid4

from src.agent.workspace.environment import load_permission_profile_control_environment
from src.agent.runtime.context import AgentRuntimeContext

from .admission.catalog import RunPluginCatalog
from .composition import get_plugin_runtime_composition
from .errors import PluginRuntimeError
from .skills.snapshot import build_skill_snapshot
from src.agent.subagents.collaboration.snapshot import AdmittedRole, capture_plugin_roles

PLUGIN_SCOPE_KEY = "plugin_scope_ref"
PLUGIN_ADMISSION_KEY = "plugin_admission_ref"


@dataclass(frozen=True, slots=True)
class LogicalPluginScope:
    reference: str
    thread_id: UUID
    logical_run_id: UUID
    catalog: RunPluginCatalog
    skills: object
    runtime: object = field(repr=False)
    permission_profile: object | None = field(default=None, repr=False)
    web_access_enabled: bool = False
    runtime_context: AgentRuntimeContext | None = field(default=None, repr=False)
    roles: tuple[AdmittedRole, ...] = ()
    _cleanup_lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False, compare=False)


async def capture_logical_scope(
    thread_id, logical_run_id, *, web_access_enabled=False, plugin_references=(),
    tool_limit=None, restored_reference=None, approval_snapshot=None, native_recovery=False,
):
    if type(web_access_enabled) is not bool:
        raise ValueError("INVALID_RUNTIME_CONTEXT")
    composition = get_plugin_runtime_composition()
    runtime = composition.local_runtime
    if runtime is None:
        raise PluginRuntimeError("scopePreparationUnavailable")

    def existing_scope():
        return next((scope for scope in composition.logical_scopes.values()
                     if scope.thread_id == thread_id and scope.logical_run_id == logical_run_id), None)

    existing = existing_scope()
    if existing is not None:
        if restored_reference is not None and existing.reference != restored_reference:
            raise PluginRuntimeError("scopeUnavailable")
        composition.admissions.require_open(existing.reference)
        return existing
    if restored_reference is not None and (
        tool_limit is None or approval_snapshot is None
        or not re.fullmatch(r"ps_[0-9a-f]{32}", restored_reference)
        or restored_reference in composition.logical_scopes
    ):
        raise PluginRuntimeError("scopeUnavailable")
    reference = restored_reference or "ps_" + uuid4().hex
    thread = str(thread_id)
    runtime.sessions.retain(thread)
    skills = None
    published = False
    try:
        if tool_limit is None:
            admitted = await runtime.admit(thread, plugin_references)
        else:
            connectors = frozenset(connector for connector, _ in tool_limit)
            admitted = await runtime.admit(thread, plugin_references, connector_limit=connectors)
        if native_recovery:
            admitted = replace(admitted, packages=())
        catalog = RunPluginCatalog(runtime, admitted, tool_limit=tool_limit)
        if approval_snapshot is not None:
            await catalog.restore_approval_calls(approval_snapshot)
        roles = await asyncio.to_thread(capture_plugin_roles, runtime, admitted) if tool_limit is None else ()
        task = asyncio.create_task(asyncio.to_thread(build_skill_snapshot, runtime, admitted))
        try:
            skills = await asyncio.shield(task)
        except asyncio.CancelledError:
            skills = await _finish_cleanup(task)
            raise
        existing = existing_scope()
        if existing is not None:
            composition.admissions.require_open(existing.reference)
            return existing
        scope = LogicalPluginScope(reference, thread_id, logical_run_id, catalog, skills, runtime,
                                   web_access_enabled=web_access_enabled, roles=roles)
        composition.admissions.open(reference, thread_id)
        composition.logical_scopes[reference] = scope
        published = True
        return scope
    finally:
        if not published:
            try:
                if skills is not None:
                    await _finish_cleanup(asyncio.create_task(asyncio.to_thread(skills.close)))
            finally:
                runtime.sessions.release(thread)


async def _finish_cleanup(task):
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            continue
    return task.result()


def resolve_logical_scope(scope_ref, thread_id):
    composition = get_plugin_runtime_composition()
    scope = composition.logical_scopes.get(scope_ref)
    if scope is None or scope.thread_id != thread_id:
        raise PluginRuntimeError("scopeUnavailable")
    composition.admissions.require_open(scope_ref)
    return scope


async def release_logical_scope(scope_ref, thread_id):
    scope = resolve_logical_scope(scope_ref, thread_id)
    get_plugin_runtime_composition().admissions.close(scope_ref)
    await _finish_cleanup(asyncio.create_task(_release_scope_resources(scope)))


async def _release_scope_resources(scope):
    composition = get_plugin_runtime_composition()
    async with scope._cleanup_lock:
        current = composition.logical_scopes.get(scope.reference)
        if current is None:
            return
        await asyncio.to_thread(scope.skills.close)
        scope.runtime.sessions.release(str(scope.thread_id))
        composition.admissions.release(scope.reference)
        composition.logical_scopes.pop(scope.reference, None)


async def settle_logical_scope(scope_ref: str):
    from src.agent.approvals.state_client import ApprovalStateClient
    composition = get_plugin_runtime_composition()
    scope = composition.logical_scopes.get(scope_ref)
    if scope is None:
        return "unverifiable"
    try:
        if composition.admissions.closing(scope_ref):
            await _finish_cleanup(asyncio.create_task(_release_scope_resources(scope)))
            return "released"
        epoch, admissions = composition.admissions.boundary(scope_ref)
        environment = load_permission_profile_control_environment(os.environ)
        async with asyncio.timeout(10):
            status, confirmed = await ApprovalStateClient(environment).read_scope_terminal(scope, admissions)
        if status != "terminal":
            return status
        if not composition.admissions.settle(scope_ref, epoch, confirmed):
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
async def borrow_logical_catalog(scope):
    get_plugin_runtime_composition().admissions.require_open(scope.reference)
    yield scope.catalog
