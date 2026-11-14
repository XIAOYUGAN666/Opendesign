import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import pytest

from app.agent.plugin_runtime.mcp.session_pool import ServerBinding, ThreadSessionPool
from app.agent.plugin_runtime.mcp.oauth import AuthorizationFlow, choose_registration
from app.agent.plugin_runtime.mcp.oauth import InstallationAuthorization, LoopbackCallback
from app.agent.plugin_runtime.admission.run_scope import capture_run_scope, validate_tool_dispatch
from app.agent.plugin_runtime.mcp.declaration import validate_servers
from app.agent.plugin_runtime.mcp.transport import connect_stdio
from app.agent.plugin_runtime.package.trust import digest


@pytest.mark.asyncio
async def test_stale_mcp_start_does_not_publish_tools():
    ready = asyncio.Event()

    @asynccontextmanager
    async def connect(_):
        await ready.wait()
        yield {"read": object()}

    pool = ThreadSessionPool(connect)
    server = ServerBinding("install", "1.0.0", "docs", "anonymous")
    await pool.prepare("thread", (server,))
    await pool.prepare("thread", ())
    ready.set()
    await asyncio.sleep(0)
    assert pool.read_thread_status("thread") == {}
    await pool.close()


@pytest.mark.asyncio
async def test_admission_keeps_binding_set_from_captured_preferences():
    first = ServerBinding("first", "1.0.0", "docs", "anonymous", "one@official")
    second = ServerBinding("second", "1.0.0", "docs", "anonymous", "two@official")
    entered = asyncio.Event()
    ready = asyncio.Event()

    @asynccontextmanager
    async def connect(binding):
        if binding == first:
            entered.set()
            await ready.wait()
        yield {"read": object()}

    pool = ThreadSessionPool(connect)
    await pool.prepare("thread", (first,))
    await entered.wait()
    admission = asyncio.create_task(capture_run_scope(pool, "thread", 7, ("one",), allowed=frozenset({first})))
    await asyncio.sleep(0)
    await pool.prepare("thread", (first, second))
    await pool.wait_for("thread", {second})
    ready.set()
    scope = await admission
    assert scope.configuration_version == 7
    assert set(scope.servers) == {first}
    await pool.close()


def test_oauth_callback_rejects_prior_installation():
    flow = AuthorizationFlow.create("old", "docs", "https://example.org/mcp", "https://example.org")
    with pytest.raises(ValueError, match="staleAuthorization"):
        flow.validate_callback("new", flow.state, flow.issuer)


def test_registration_priority():
    assert choose_registration("pre", True, True) == "provided"
    assert choose_registration(None, True, True) == "cimd"
    assert choose_registration(None, False, True) == "dcr"


@pytest.mark.asyncio
async def test_loopback_callback_and_installation_owned_storage():
    import httpx
    from mcp.shared.auth import OAuthToken

    async with LoopbackCallback("/callback/docs") as callback, httpx.AsyncClient(trust_env=False) as client:
        assert (await client.get(callback.url, params={"code": "test", "state": "opaque"})).status_code == 200
        assert (await callback.wait()).code == "test"
    values = {}
    callbacks = (values.get, values.__setitem__, lambda key: values.pop(key, None))
    first = InstallationAuthorization("one", "docs", "https://example.org/mcp", "account", *callbacks)
    second = InstallationAuthorization("two", "docs", "https://example.org/mcp", "account", *callbacks)
    token = OAuthToken(access_token="fixture", token_type="Bearer")
    await first.set_tokens(token)
    assert (await first.get_tokens()).access_token == "fixture"
    assert await second.get_tokens() is None
    first.clear()
    with pytest.raises(ValueError, match="staleAuthorization"):
        await first.set_tokens(token)
    assert not values


def test_remote_declaration_rejects_auth_headers_and_local_urls():
    manifest = {"extensions": {"ai.opendesign.desktop": {"remoteMcp": {"docs": {"type": "none"}}}}}
    entry = {"type": "streamable-http", "url": "https://example.org/mcp"}
    assert "docs" in validate_servers(manifest, {"mcpServers": {"docs": entry}})
    with pytest.raises(ValueError, match="invalidMcpHeaders"):
        validate_servers(manifest, {"mcpServers": {"docs": {**entry, "headers": {"Authorization": "fixture"}}}})
    with pytest.raises(ValueError, match="invalidMcpUrl"):
        validate_servers(manifest, {"mcpServers": {"docs": {**entry, "url": "https://127.0.0.1/mcp"}}})


def test_pending_tool_rejected_after_package_version_change():
    old = ServerBinding("install", "1.0.0", "docs", "anonymous")
    new = ServerBinding("install", "2.0.0", "docs", "anonymous")
    with pytest.raises(ValueError, match="toolBindingUnavailable"):
        validate_tool_dispatch(old, "schema", new, "schema")


@pytest.mark.asyncio
async def test_real_stdio_initialize_discover_call_and_close():
    executable = Path(sys.executable).resolve()
    script = (
        "from mcp.server.mcpserver import MCPServer\n"
        "server=MCPServer('test')\n"
        "@server.tool()\n"
        "def read() -> str:\n"
        "    return 'real stdio'\n"
        "server.run()\n"
    )
    async with connect_stdio(
        executable.parent, "./" + executable.name, ["-c", script],
        digest(executable.read_bytes()),
    ) as tools:
        result = await tools["read"].call({})
        assert not result.is_error
        assert result.content[0].text == "real stdio"


@pytest.mark.asyncio
async def test_thread_subscription_expiry_respects_pending_approval():
    now = [0]
    pool = ThreadSessionPool(None, idle_seconds=60, clock=lambda: now[0])
    pool.subscribe_thread("thread", "window")
    pool.retain("thread")
    now[0] = 100
    pool.reap()
    assert "thread" in pool.threads
    pool.release("thread")
    now[0] = 160
    pool.reap()
    assert "thread" not in pool.threads


@pytest.mark.asyncio
async def test_two_threads_reuse_and_release_independent_stdio_sessions():
    executable = Path(sys.executable).resolve()
    checksum = digest(executable.read_bytes())
    script = (
        "import os\n"
        "from mcp.server.mcpserver import MCPServer\n"
        "server=MCPServer('test')\n"
        "@server.tool()\n"
        "def process_id() -> int:\n"
        "    return os.getpid()\n"
        "server.run()\n"
    )
    now = [0]
    connections = []

    @asynccontextmanager
    async def connect(binding):
        connections.append(binding)
        async with connect_stdio(executable.parent, "./" + executable.name, ["-c", script], checksum) as tools:
            yield tools

    pool = ThreadSessionPool(connect, idle_seconds=60, clock=lambda: now[0])
    binding = ServerBinding("install", "1.0.0", "docs", "", "example@official")

    async def get_process_id(thread):
        status = await pool.wait_for(thread, {binding})
        tool = status[binding]["tools"]["process_id"]
        result = await pool.call(thread, binding, "process_id", tool.fingerprint, {})
        return result.content[0].text

    try:
        pool.subscribe_thread("first", "window")
        pool.subscribe_thread("second", "window")
        await pool.prepare("first", (binding,))
        await pool.prepare("second", (binding,))
        first, second = await asyncio.gather(get_process_id("first"), get_process_id("second"))
        assert first != second
        pool.unsubscribe_thread("first", "window")
        now[0] = 15
        pool.subscribe_thread("first", "window")
        await pool.prepare("first", (binding,))
        assert await get_process_id("first") == first
        assert len(connections) == 2

        pool.unsubscribe_thread("first", "window")
        pool.subscribe_thread("second", "window", ttl=120)
        now[0] = 75
        pool.reap()
        assert "first" not in pool.threads
        assert await get_process_id("second") == second
        pool.subscribe_thread("first", "window")
        await pool.prepare("first", (binding,))
        assert await get_process_id("first") != first
        assert len(connections) == 3
    finally:
        await pool.close()
