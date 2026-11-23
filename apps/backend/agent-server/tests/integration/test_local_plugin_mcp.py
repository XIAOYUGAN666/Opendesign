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


async def test_ordinary_configuration_keeps_the_existing_logical_run_on_its_connection():
    port = 2000

    @asynccontextmanager
    async def connect(_binding):
        yield {"port": port}

    server = ServerBinding("install", "1.0.0", "rhino", "anonymous")
    pool = ThreadSessionPool(connect)
    pool.retain("existing")
    try:
        await pool.prepare("existing", (server,))
        current = (await pool.wait_for("existing", {server}))[server]
        assert current["tools"]["port"] == 2000

        port = 1999
        pool.configuration_changed(server.installation_id, server.server)
        await pool.prepare("existing", (server,))
        assert pool.read_thread_status("existing")[server] == current

        await pool.prepare("another", (server,))
        assert (await pool.wait_for("another", {server}))[server]["tools"]["port"] == 1999

        pool.release("existing")
        await pool.prepare("existing", (server,))
        reopened = (await pool.wait_for("existing", {server}))[server]
        assert reopened["tools"]["port"] == 1999
        assert reopened["generation"] != current["generation"]
    finally:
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
        assert tools.server_name == "test"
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


@pytest.mark.asyncio
@pytest.mark.parametrize("registration", ["provided", "cimd", "dcr"])
async def test_sdk_oauth_registration_exchanges_resource_bound_public_token(registration):
    import base64
    import hashlib
    from urllib.parse import parse_qs, urlsplit

    import httpx2
    from mcp.shared.auth import AuthorizationCodeResult
    from app.agent.plugin_runtime.mcp.oauth import public_client

    resource = "https://tools.example.com/mcp"
    issuer = "https://login.example.com"
    redirect = "http://127.0.0.1:47832/mcp/oauth/callback"
    metadata_url = "https://app.example.com/oauth/client.json"
    client_id = {"provided": "registered", "cimd": metadata_url, "dcr": "dynamic"}[registration]
    storage = {}
    requested = []
    authorization = {}

    async def open_browser(url):
        authorization.update(parse_qs(urlsplit(url).query))
        assert authorization["client_id"] == [client_id]
        assert authorization["resource"] == [resource]
        assert authorization["code_challenge_method"] == ["S256"]

    async def callback():
        return AuthorizationCodeResult(code="fixture-code", state=authorization["state"][0], iss=issuer)

    async def respond(request):
        path = request.url.path
        requested.append(path)
        if path == "/mcp":
            if request.headers.get("authorization") == "Bearer fixture-token":
                return httpx2.Response(200, json={"ok": True})
            return httpx2.Response(401, headers={
                "WWW-Authenticate": 'Bearer resource_metadata="https://tools.example.com/.well-known/oauth-protected-resource/mcp"',
            })
        if path == "/.well-known/oauth-protected-resource/mcp":
            return httpx2.Response(200, json={"resource": resource, "authorization_servers": [issuer]})
        if path == "/.well-known/oauth-authorization-server":
            return httpx2.Response(200, json={
                "issuer": issuer, "authorization_endpoint": issuer + "/authorize",
                "token_endpoint": issuer + "/token", "registration_endpoint": issuer + "/register",
                "response_types_supported": ["code"], "grant_types_supported": ["authorization_code"],
                "token_endpoint_auth_methods_supported": ["none"],
                "code_challenge_methods_supported": ["S256"],
                "client_id_metadata_document_supported": True,
            })
        if path == "/register":
            return httpx2.Response(201, json={
                "client_id": client_id, "redirect_uris": [redirect], "token_endpoint_auth_method": "none",
            })
        if path == "/token":
            fields = parse_qs((await request.aread()).decode())
            assert fields["resource"] == [resource]
            assert fields["client_id"] == [client_id]
            assert fields["redirect_uri"] == [redirect]
            assert "client_secret" not in fields and "authorization" not in request.headers
            challenge = base64.urlsafe_b64encode(hashlib.sha256(fields["code_verifier"][0].encode()).digest())
            assert authorization["code_challenge"] == [challenge.decode().rstrip("=")]
            return httpx2.Response(200, json={"access_token": "fixture-token", "token_type": "Bearer"})
        pytest.fail(f"Unexpected request path {path}")

    credentials = InstallationAuthorization(
        "install", "test", resource, "test", storage.get,
        lambda key, value: storage.__setitem__(key, value.encode()), lambda key: storage.pop(key, None),
    )
    auth = public_client(
        resource, redirect, credentials,
        registered_id=client_id if registration == "provided" else None,
        metadata_url=metadata_url if registration != "dcr" else None,
        redirect_handler=open_browser, callback_handler=callback,
    )
    async with httpx2.AsyncClient(auth=auth, transport=httpx2.MockTransport(respond)) as client:
        response = await client.post(resource)
    assert response.status_code == 200
    assert requested.count("/register") == (1 if registration == "dcr" else 0)
    assert (await credentials.get_tokens()).access_token == "fixture-token"
    credentials.clear()
    assert not storage
