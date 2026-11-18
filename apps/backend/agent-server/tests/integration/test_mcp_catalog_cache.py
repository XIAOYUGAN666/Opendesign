import asyncio
import sys
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path

import pytest
from mcp.shared.exceptions import MCPError
from mcp.types import CONNECTION_CLOSED, Tool, ToolAnnotations

from app.agent.plugin_runtime.mcp.discovery import DiscoveredTool
from app.agent.plugin_runtime.mcp.session_pool import ServerBinding, ThreadSessionPool
from app.agent.plugin_runtime.mcp.transport import SessionTools, connect_stdio
from app.agent.plugin_runtime.package.trust import digest


def _tool(fingerprint="contract"):
    return DiscoveredTool(
        Tool(
            name="inspect",
            input_schema={"type": "object"},
            annotations=ToolAnnotations(read_only_hint=True),
            meta={"private": "session-specific"},
        ),
        fingerprint,
        object(),
    )


def _stdio_connector(script, *args):
    executable = Path(sys.executable).resolve()
    executable_digest = digest(executable.read_bytes())

    @asynccontextmanager
    async def connect(_binding):
        async with connect_stdio(
            executable.parent, "./" + executable.name, ["-c", script, *args], executable_digest,
        ) as tools:
            yield tools

    return connect


@pytest.mark.asyncio
async def test_catalog_survives_thread_retirement_without_sharing_session_or_risk():
    now = [0.0]
    binding = ServerBinding("installation", "1", "server", "", "plugin@official")
    live_tool = _tool()

    @asynccontextmanager
    async def connect(_binding):
        yield {"inspect": live_tool}

    pool = ThreadSessionPool(connect, idle_seconds=1, clock=lambda: now[0])
    try:
        await pool.prepare("first", (binding,))
        await pool.wait_for("first", {binding})
        assert pool.cached_tools(binding) == {}

        reusable = replace(binding, catalog_cacheable=True)
        await pool.prepare("first", (reusable,))
        await pool.wait_for("first", {reusable})
        pool.reap()
        now[0] = 2.0
        pool.reap()
        assert not pool.read_thread_status("first")

        cached = pool.cached_tools(reusable)["inspect"]
        assert cached.fingerprint == live_tool.fingerprint
        assert cached.descriptor.input_schema == live_tool.descriptor.input_schema
        assert cached.descriptor.annotations is None and cached.descriptor.meta is None
        assert not hasattr(cached, "session")
        cached.descriptor.input_schema["type"] = "poisoned"
        assert pool.cached_tools(reusable)["inspect"].descriptor.input_schema == {"type": "object"}

        assert pool.cached_tools(replace(reusable, authorization="different-account")) == {}
        assert pool.cached_tools(replace(reusable, version="2")) == {}
        now[0] = 3600.0
        assert pool.cached_tools(reusable) == {}
    finally:
        await pool.close()


@pytest.mark.asyncio
async def test_invalidation_blocks_pending_publication_and_the_previous_live_revision():
    binding = ServerBinding("installation", "1", "server", "", "plugin@official", catalog_cacheable=True)
    release = asyncio.Event()
    tools = SessionTools({"inspect": _tool()})
    pending = SessionTools({"inspect": _tool()})
    connections = iter((tools, pending))

    @asynccontextmanager
    async def connect(_binding):
        live = next(connections)
        if live is pending:
            await release.wait()
        yield live

    pool = ThreadSessionPool(connect)
    try:
        await pool.prepare("live", (binding,))
        initial = (await pool.wait_for("live", {binding}))[binding]
        assert pool.cached_tools(binding)
        await pool.prepare("pending", (binding,))
        assert not (await pool.wait_for("pending", {binding}, timeout=0))[binding]["ready"]

        tools.invalidate_catalog()
        assert not pool.read_thread_status("live")[binding]["ready"]
        assert not pool.cached_tools(binding)
        tools.publish_catalog({"inspect": _tool()}, revision=tools.catalog_revision)
        live = (await pool.wait_for("live", {binding}))[binding]
        assert live["catalogRevision"] > initial["catalogRevision"]
        with pytest.raises(ValueError, match="toolBindingUnavailable"):
            await pool.call(
                "live", binding, "inspect", "contract", {},
                generation=initial["generation"], catalog_revision=initial["catalogRevision"],
            )

        release.set()
        assert (await pool.wait_for("pending", {binding}))[binding]["ready"]
        assert not pool.cached_tools(binding)
    finally:
        await pool.close()


@pytest.mark.asyncio
async def test_std_io_core_notification_invalidates_cached_definitions_and_reloads_live_tools():
    script = '''
from mcp.server.mcpserver import Context, MCPServer

server = MCPServer("catalog-notification-fixture")

@server.tool()
def obsolete() -> str:
    return "obsolete"

def replacement() -> str:
    return "current"

@server.tool()
async def replace_catalog(ctx: Context) -> str:
    server.remove_tool("obsolete")
    server.add_tool(replacement)
    await ctx.session.send_tool_list_changed()
    return "updated"

server.run()
'''
    binding = ServerBinding("installation", "1", "server", "", "plugin@official", catalog_cacheable=True)
    pool = ThreadSessionPool(_stdio_connector(script))
    try:
        await pool.prepare("thread", (binding,))
        status = (await pool.wait_for("thread", {binding}))[binding]
        assert "obsolete" in status["tools"] and "obsolete" in pool.cached_tools(binding)
        update = status["tools"]["replace_catalog"]
        result = await pool.call("thread", binding, "replace_catalog", update.fingerprint, {})
        assert not result.is_error

        async with asyncio.timeout(3):
            while True:
                current = pool.read_thread_status("thread")[binding]
                if current["ready"] and "replacement" in current["tools"]:
                    break
                await asyncio.sleep(0.01)
        assert current["catalogRevision"] > status["catalogRevision"]
        assert "obsolete" not in current["tools"]
        assert not pool.cached_tools(binding)
    finally:
        await pool.close()


@pytest.mark.asyncio
async def test_disconnected_std_io_session_recovers_with_a_new_generation():
    script = '''
import os
from mcp.server.mcpserver import MCPServer

server = MCPServer("catalog-disconnect-fixture")

@server.tool()
def disconnect() -> str:
    os._exit(0)

server.run()
'''
    binding = ServerBinding("installation", "1", "server", "", "plugin@official", catalog_cacheable=True)
    now = [0.0]
    pool = ThreadSessionPool(_stdio_connector(script), clock=lambda: now[0])
    try:
        await pool.prepare("thread", (binding,))
        original = (await pool.wait_for("thread", {binding}))[binding]
        tool = original["tools"]["disconnect"]
        with pytest.raises(MCPError) as error:
            await pool.call("thread", binding, "disconnect", tool.fingerprint, {})
        assert error.value.code == CONNECTION_CLOSED
        disconnected = pool.read_thread_status("thread")[binding]
        assert not disconnected["ready"] and disconnected["error"] == "mcpConnectionFailed"

        now[0] = 10.0
        async with asyncio.timeout(3):
            while True:
                await pool.prepare("thread", (binding,))
                if pool.read_thread_status("thread")[binding]["generation"] != original["generation"]:
                    break
                await asyncio.sleep(0.01)
        current = (await pool.wait_for("thread", {binding}))[binding]
        assert current["ready"]
        with pytest.raises(ValueError, match="toolBindingUnavailable"):
            await pool.call("thread", binding, "disconnect", tool.fingerprint, {},
                            generation=original["generation"])
    finally:
        await pool.close()


@pytest.mark.asyncio
async def test_idle_stdio_eof_retires_ready_session_without_a_tool_call(tmp_path):
    exit_trigger = tmp_path / "exit"
    script = '''
import os
import sys
import time
from pathlib import Path
from threading import Thread

from mcp.server.mcpserver import MCPServer

server = MCPServer("idle-disconnect-fixture")

@server.tool()
def inspect() -> str:
    return "available"

def exit_when_requested():
    trigger = Path(sys.argv[1])
    while not trigger.exists():
        time.sleep(0.01)
    os._exit(0)

Thread(target=exit_when_requested, daemon=True).start()
server.run()
'''
    binding = ServerBinding("installation", "1", "server", "", "plugin@official", catalog_cacheable=True)
    pool = ThreadSessionPool(_stdio_connector(script, str(exit_trigger)))
    try:
        await pool.prepare("thread", (binding,))
        initial = (await pool.wait_for("thread", {binding}))[binding]
        assert initial["ready"] and "inspect" in initial["tools"]
        exit_trigger.touch()
        async with asyncio.timeout(3):
            while True:
                disconnected = pool.read_thread_status("thread")[binding]
                if not disconnected["ready"]:
                    break
                await asyncio.sleep(0.01)
        assert disconnected["error"] == "mcpConnectionFailed"
        assert disconnected["generation"] == initial["generation"]
        with pytest.raises(ValueError, match="toolBindingUnavailable"):
            await pool.call("thread", binding, "inspect", initial["tools"]["inspect"].fingerprint, {})
    finally:
        await pool.close()
