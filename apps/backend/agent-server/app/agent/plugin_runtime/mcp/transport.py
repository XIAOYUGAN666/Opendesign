"""Open standard MCP sessions using the locked SDK transports."""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client
from mcp.client.extension import NotificationBinding
from mcp.client.streamable_http import streamable_http_client
from mcp.types import NotificationParams

from ..install.setup import _windows_child_path
from ..package.manifest import package_path
from ..package.trust import digest
from .discovery import discover_tools


@asynccontextmanager
async def _session_tools(reader, writer):
    tools = {}
    changed = asyncio.Event()

    async def invalidate(_):
        changed.set()

    binding = NotificationBinding(
        method="notifications/tools/list_changed",
        params_type=NotificationParams, handler=invalidate,
    )
    async with ClientSession(
        reader, writer, read_timeout_seconds=30, notification_bindings=[binding]
    ) as session:
        try:
            async with asyncio.timeout(15):
                await session.initialize()
                tools.update(await discover_tools(session))
        except TimeoutError as error:
            raise ValueError("mcpStartupTimeout") from error

        async def refresh():
            while True:
                await changed.wait()
                changed.clear()
                tools.clear()
                refreshed = await discover_tools(session)
                if not changed.is_set():
                    tools.update(refreshed)

        async with asyncio.TaskGroup() as group:
            task = group.create_task(refresh())
            try:
                yield tools
            finally:
                task.cancel()


def _verified_entry(root: Path, command: str, checksum: str) -> Path:
    root = root.resolve(strict=True)
    entry = root.joinpath(*package_path(command.removeprefix("./"))).resolve(strict=True)
    if not entry.is_relative_to(root) or digest(entry.read_bytes()) != checksum:
        raise ValueError("invalidMcpCommand")
    return entry


@asynccontextmanager
async def connect_stdio(root: Path, command: str, args: list[str], checksum: str, env=None):
    entry = await asyncio.to_thread(_verified_entry, root, command, checksum)
    params = StdioServerParameters(
        command=_windows_child_path(entry), args=args, cwd=Path(_windows_child_path(root)), env=env,
    )
    async with stdio_client(params) as (reader, writer):
        async with _session_tools(reader, writer) as tools:
            yield tools


@asynccontextmanager
async def connect_https(url: str, client=None):
    async with streamable_http_client(url, http_client=client) as streams:
        async with _session_tools(streams[0], streams[1]) as tools:
            yield tools
