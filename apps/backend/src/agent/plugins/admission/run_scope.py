"""Freeze the eligible MCP bindings for one logical Run."""

from dataclasses import dataclass
from collections.abc import Mapping
from types import MappingProxyType

from ..mcp.session_pool import ServerBinding, ThreadSessionPool


@dataclass(frozen=True, slots=True)
class RunScope:
    thread_id: str
    configuration_version: int
    servers: object
    unavailable_servers: tuple[tuple[str, str], ...] = ()
    preferences: Mapping | None = None
    packages: tuple = ()
    allowed_bindings: frozenset[ServerBinding] = frozenset()


async def capture_run_scope(
    pool: ThreadSessionPool, thread_id: str, configuration_version: int,
    referenced_plugin_ids: tuple[str, ...], preferences: Mapping | None = None,
    *, allowed: frozenset[ServerBinding] | None = None, packages: tuple = (),
) -> RunScope:
    status = pool.read_thread_status(thread_id)
    bindings = frozenset(status) if allowed is None else allowed
    requested = {server for server in bindings
                 if server.plugin_id in referenced_plugin_ids or server.plugin_id.rsplit("@", 1)[0] in referenced_plugin_ids}
    if requested:
        await pool.wait_for(thread_id, requested)
        status = pool.read_thread_status(thread_id)
    return RunScope(
        thread_id, configuration_version,
        MappingProxyType({server: MappingProxyType(entry["tools"]) for server, entry in status.items()
                          if entry["ready"] and server in bindings}),
        tuple(sorted((server.plugin_id, server.server) for server in requested if not status.get(server, {}).get("ready"))),
        preferences,
        packages,
        bindings,
    )


def validate_tool_dispatch(
    original: ServerBinding, original_schema: str,
    current: ServerBinding | None, current_schema: str | None,
) -> None:
    if original != current or original_schema != current_schema:
        raise ValueError("toolBindingUnavailable")
