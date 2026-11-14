"""Freeze tool bindings at admission and recheck them before dispatch."""

from dataclasses import dataclass
from types import MappingProxyType

from ..mcp.session_pool import ServerBinding, ThreadSessionPool


@dataclass(frozen=True, slots=True)
class RunScope:
    thread_id: str
    configuration_version: int
    servers: object


async def capture_run_scope(
    pool: ThreadSessionPool, thread_id: str, configuration_version: int,
    referenced_plugin_ids: tuple[str, ...],
) -> RunScope:
    status = pool.read_thread_status(thread_id)
    requested = {server for server in status if server.plugin_id in referenced_plugin_ids}
    if requested:
        await pool.wait_for(thread_id, requested)
        status = pool.read_thread_status(thread_id)
    return RunScope(thread_id, configuration_version, MappingProxyType({
        server: MappingProxyType(entry["tools"])
        for server, entry in status.items() if entry["ready"]
    }))


def validate_tool_dispatch(
    original: ServerBinding, original_schema: str,
    current: ServerBinding | None, current_schema: str | None,
) -> None:
    if original != current or original_schema != current_schema:
        raise ValueError("toolBindingUnavailable")
