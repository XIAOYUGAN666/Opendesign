"""Open standard MCP sessions using the locked SDK transports."""

import asyncio
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from anyio import ClosedResourceError, EndOfStream
from mcp import ClientSession, StdioServerParameters, stdio_client
from mcp.client.session import IncomingMessage
from mcp.client.streamable_http import streamable_http_client
from mcp.types import ToolListChangedNotification

from ..install.setup import _windows_child_path
from ..package.manifest import package_path
from ..package.trust import digest
from .discovery import DiscoveredTool, discover_tools


class _ObservedReader:
    """Observe transport EOF while leaving all reads and dispatch with the SDK."""

    def __init__(self, reader, disconnected: asyncio.Event):
        self.reader = reader
        self.disconnected = disconnected

    @property
    def last_context(self):
        return getattr(self.reader, "last_context", None)

    async def receive(self):
        try:
            return await self.reader.receive()
        except (EndOfStream, ClosedResourceError):
            self.disconnected.set()
            raise

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            return await self.receive()
        except EndOfStream:
            raise StopAsyncIteration from None

    async def aclose(self):
        await self.reader.aclose()

    async def __aenter__(self):
        await self.reader.__aenter__()
        return self

    async def __aexit__(self, *error):
        return await self.reader.__aexit__(*error)


class SessionTools(dict[str, DiscoveredTool]):
    def __init__(self, tools: dict[str, DiscoveredTool] | None = None):
        super().__init__(tools or {})
        self.server_name: str | None = None
        self.catalog_revision = 0
        self.catalog_ready = asyncio.Event()
        self.disconnected = asyncio.Event()
        if tools is not None:
            self.catalog_ready.set()
        self.on_invalidate: Callable[[], None] | None = None

    def invalidate_catalog(self) -> None:
        self.catalog_revision += 1
        self.catalog_ready.clear()
        self.clear()
        if self.on_invalidate is not None:
            self.on_invalidate()

    def publish_catalog(self, tools: dict[str, DiscoveredTool], *, revision: int) -> bool:
        if revision != self.catalog_revision:
            return False
        self.clear()
        self.update(tools)
        self.catalog_ready.set()
        return True


@asynccontextmanager
async def _session_tools(reader, writer, *, tool_timeout: float | None = None):
    tools = SessionTools()
    changed = asyncio.Event()

    async def on_message(message: IncomingMessage):
        if isinstance(message, ToolListChangedNotification):
            tools.invalidate_catalog()
            changed.set()

    async with ClientSession(
        _ObservedReader(reader, tools.disconnected), writer,
        read_timeout_seconds=30, message_handler=on_message,
    ) as session:
        async def list_current_catalog():
            while True:
                changed.clear()
                revision = tools.catalog_revision
                discovered = await discover_tools(session, call_timeout=tool_timeout)
                if tools.publish_catalog(discovered, revision=revision):
                    return

        try:
            async with asyncio.timeout(15):
                initialized = await session.initialize()
                info = initialized.server_info
                tools.server_name = (info.title or "").strip() or info.name.strip()
                await list_current_catalog()
        except TimeoutError as error:
            raise ValueError("mcpStartupTimeout") from error

        async def refresh():
            while True:
                await changed.wait()
                await list_current_catalog()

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
async def connect_stdio(root: Path, command: str, args: list[str], checksum: str, env=None, *, tool_timeout: float | None = None):
    entry = await asyncio.to_thread(_verified_entry, root, command, checksum)
    params = StdioServerParameters(
        command=_windows_child_path(entry), args=args, cwd=Path(_windows_child_path(root)), env=env,
    )
    async with stdio_client(params) as (reader, writer):
        async with _session_tools(reader, writer, tool_timeout=tool_timeout) as tools:
            yield tools


@asynccontextmanager
async def connect_https(url: str, client=None):
    async with streamable_http_client(url, http_client=client) as streams:
        async with _session_tools(streams[0], streams[1]) as tools:
            yield tools
