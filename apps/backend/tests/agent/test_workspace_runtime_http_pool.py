from __future__ import annotations

import asyncio
import ssl
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest

from src.agent.workspace import http_client
from src.agent.workspace.api_server_client import ApiServerWorkspaceClient
from src.agent.workspace.thread_client import AgentRuntimeThreadClient
from src.agent.workspace.environment import WorkspaceControlEnvironment


def environment(port=8123, token="first"):
    return WorkspaceControlEnvironment(
        agent_server_url=f"http://127.0.0.1:{port}",
        agent_server_runtime_token=token,
        api_server_url=f"http://127.0.0.1:{port + 1}",
        api_server_agent_token=token,
    )


@pytest.mark.asyncio
async def test_runtime_requests_reuse_pool_without_caching_identity(monkeypatch):
    created, requests = [], []
    original = httpx.AsyncClient

    def reply(request):
        requests.append(request)
        return httpx.Response(200, json=[])

    def create(**kwargs):
        client = original(**kwargs, transport=httpx.MockTransport(reply))
        created.append(client)
        return client

    monkeypatch.setattr(http_client.httpx, "AsyncClient", create)
    async with http_client.workspace_http_client_lifespan():
        for port, token in [(8123, "first"), (9123, "second")]:
            current = environment(port, token)
            await asyncio.gather(
                AgentRuntimeThreadClient(current)._request(uuid4()),
                ApiServerWorkspaceClient(current).list_unresolved_workspace_run_leases(),
            )
        assert len(created) == 1
        assert not created[0].is_closed
    assert created[0].is_closed
    assert len(requests) == 4
    assert [r.url.port for r in requests] == [8123, 8124, 9123, 9124]
    assert [r.headers["authorization"] for r in requests] == ["Bearer first"] * 2 + ["Bearer second"] * 2
    assert all(r.extensions["timeout"] == {"connect": 2.0, "read": 3.0, "write": 3.0, "pool": 5.0} for r in requests)


@pytest.mark.asyncio
async def test_sdk_identity_replacement_waits_for_inflight_borrow(caplog):
    caplog.set_level("DEBUG", logger="src.agent.workspace.read_timing")
    async with http_client.workspace_http_client_lifespan():
        async with http_client.workspace_runtime_sdk_client(environment()) as first:
            async with http_client.workspace_runtime_sdk_client(environment()) as same:
                assert first is same
            async with http_client.workspace_runtime_sdk_client(environment(9123, "second")) as second:
                assert first is not second
                assert not first.http.client.is_closed
            assert not first.http.client.is_closed
        assert first.http.client.is_closed
        assert not second.http.client.is_closed
    assert second.http.client.is_closed
    timings = [record for record in caplog.records if record.name == "src.agent.workspace.read_timing"]
    assert [record.stage for record in timings] == ["sdk-slot-create"] * 2
    assert all(record.elapsed_ms >= 0 for record in timings)


@pytest.mark.asyncio
async def test_cancellation_does_not_close_borrowed_sdk_client():
    entered = asyncio.Event()
    clients = []

    async def borrower():
        async with http_client.workspace_runtime_sdk_client(environment()) as client:
            clients.append(client)
            entered.set()
            await asyncio.Event().wait()

    async with http_client.workspace_http_client_lifespan():
        task = asyncio.create_task(borrower())
        await asyncio.wait_for(entered.wait(), timeout=2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not clients[0].http.client.is_closed
    assert clients[0].http.client.is_closed


@pytest.mark.asyncio
async def test_warm_concurrent_runtime_reads_do_not_construct_clients(monkeypatch):
    original = httpx.AsyncClient
    requests = []

    async def reply(request):
        requests.append(request)
        await asyncio.sleep(0)
        return httpx.Response(200, json=[])

    def create(**kwargs):
        kwargs["transport"] = httpx.MockTransport(reply)
        return original(**kwargs)

    monkeypatch.setattr(http_client.httpx, "AsyncClient", create)
    ticks = []
    async with http_client.workspace_http_client_lifespan():
        async with http_client.workspace_runtime_sdk_client(environment()):
            pass

        def forbidden(*args, **kwargs):
            pytest.fail("warm runtime paths must not synchronously construct HTTP/SSL clients")

        monkeypatch.setattr(http_client.httpx, "AsyncClient", forbidden)
        monkeypatch.setattr(http_client.httpx, "AsyncHTTPTransport", forbidden)
        monkeypatch.setattr(ssl, "create_default_context", forbidden)

        async def readiness_and_end():
            async with http_client.workspace_runtime_sdk_client(environment()):
                await asyncio.gather(
                    AgentRuntimeThreadClient(environment())._request(uuid4()),
                    ApiServerWorkspaceClient(environment()).list_unresolved_workspace_run_leases(),
                )

        async def heartbeat():
            for _ in range(10):
                ticks.append(True)
                await asyncio.sleep(0)

        await asyncio.gather(heartbeat(), *(readiness_and_end() for _ in range(10)))
    assert len(requests) == 20
    assert len(ticks) == 10


@pytest.mark.asyncio
async def test_injected_transport_stays_outside_application_pool():
    class Transport(httpx.MockTransport):
        closed = False

        async def aclose(self):
            self.closed = True

    transport = Transport(lambda _: httpx.Response(200, json=[]))
    async with http_client.workspace_http_client_lifespan():
        async with http_client.workspace_http_client() as pooled:
            await ApiServerWorkspaceClient(environment(), transport=transport).list_unresolved_workspace_run_leases()
            assert transport.closed
            assert not pooled.is_closed


@pytest.mark.asyncio
async def test_sdk_isolated_across_loops_and_failed_lifespan_closes_all():
    clients = []
    with pytest.raises(RuntimeError, match="startup failed"):
        async with http_client.workspace_http_client_lifespan():
            async with http_client.workspace_runtime_sdk_client(environment()) as first:
                clients.append(first)

                async def isolated():
                    async with http_client.workspace_runtime_sdk_client(environment()) as other:
                        assert other is not first
                        clients.append(other)

                await asyncio.to_thread(lambda: asyncio.run(isolated()))
                assert clients[1].http.client.is_closed
                assert not first.http.client.is_closed
            async with http_client.workspace_runtime_sdk_client(environment(9123, "second")) as second:
                clients.append(second)
                assert second.http.client.base_url.port == 9123
                assert second.http.client.headers["authorization"] == "Bearer second"
            raise RuntimeError("startup failed")
    assert all(client.http.client.is_closed for client in clients)


@pytest.mark.asyncio
async def test_sdk_constructor_failure_closes_http_client(monkeypatch):
    clients = []
    original = httpx.AsyncClient

    def create(**kwargs):
        client = original(**kwargs)
        clients.append(client)
        return client

    def fail(_):
        raise RuntimeError("SDK construction failed")

    monkeypatch.setattr(http_client.httpx, "AsyncClient", create)
    monkeypatch.setattr(http_client, "LangGraphClient", fail)
    async with http_client.workspace_http_client_lifespan():
        with pytest.raises(RuntimeError, match="SDK construction failed"):
            async with http_client.workspace_runtime_sdk_client(environment()):
                pytest.fail("failed constructor yielded")
        assert clients[1].is_closed
        assert not clients[0].is_closed
    assert clients[0].is_closed


@pytest.mark.asyncio
async def test_pooled_raw_and_sdk_clients_reject_cookies_across_requests(monkeypatch):
    original = httpx.AsyncClient
    requests = []

    def reply(request):
        requests.append(request)
        return httpx.Response(200, json=[], headers={"set-cookie": "authority=old; Path=/"})

    def create(**kwargs):
        kwargs["transport"] = httpx.MockTransport(reply)
        return original(**kwargs)

    monkeypatch.setattr(http_client.httpx, "AsyncClient", create)
    async with http_client.workspace_http_client_lifespan():
        await AgentRuntimeThreadClient(environment())._request(uuid4())
        await ApiServerWorkspaceClient(environment()).list_unresolved_workspace_run_leases()
        await asyncio.gather(*(AgentRuntimeThreadClient(environment())._request(uuid4()) for _ in range(4)))
        async with http_client.workspace_http_client() as raw:
            assert list(raw.cookies.jar) == []
        for port, token in [(8123, "first"), (8123, "second")]:
            async with http_client.workspace_runtime_sdk_client(environment(port, token)) as sdk:
                await sdk.threads.search()
                await sdk.threads.search()
                assert list(sdk.http.client.cookies.jar) == []
    assert len(requests) == 10
    assert all("cookie" not in request.headers for request in requests)


@pytest.mark.asyncio
@pytest.mark.parametrize("close_error", [RuntimeError("close failed"), asyncio.CancelledError()])
@pytest.mark.parametrize("body_fails", [False, True])
async def test_lifespan_attempts_all_closes_and_preserves_initial_error(monkeypatch, close_error, body_fails):
    closed = []
    body_error = ValueError("body failed")
    expected = body_error if body_fails else close_error
    with pytest.raises(type(expected)) as raised:
        async with http_client.workspace_http_client_lifespan():
            async with http_client.workspace_http_client() as raw:
                pass
            async with http_client.workspace_runtime_sdk_client(environment()) as sdk:
                pass
            # Include a second owned slot to prove one failing SDK close does
            # not skip the rest of the registry (set iteration is unordered).
            extra = await http_client._new_sdk_slot(environment(9123, "second"))
            http_client._sdk_slots.add(extra)
            original_sdk_close = sdk.http.client.aclose
            original_extra_close = extra.http.aclose
            original_raw_close = raw.aclose

            async def fail_close():
                closed.append("sdk")
                await original_sdk_close()
                raise close_error

            async def raw_close():
                closed.append("raw")
                await original_raw_close()

            async def extra_close():
                closed.append("extra")
                await original_extra_close()
                raise close_error

            monkeypatch.setattr(sdk.http.client, "aclose", fail_close)
            monkeypatch.setattr(raw, "aclose", raw_close)
            monkeypatch.setattr(extra.http, "aclose", extra_close)
            if body_fails:
                raise body_error
    assert raised.value is expected
    assert set(closed[:2]) == {"sdk", "extra"}
    assert closed[2:] == ["raw"]
    assert http_client._active is None
    assert http_client._sdk_current is None
    assert not http_client._sdk_slots


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [None, "binding", "thread-metadata", "recovery-lease-store"])
async def test_readiness_timing_is_safe_and_emitted_on_failure(monkeypatch, caplog, failure):
    from starlette.requests import Request
    from src.interfaces.langgraph.routes import workspace_runtime
    from src.agent.workspace.types import WorkspaceRuntimeClientError
    from src.agent.workspace.api_client import WorkspaceRuntimeBindingError

    caplog.set_level("DEBUG", logger="src.agent.workspace.read_timing")
    workspace_id, thread_id = uuid4(), uuid4()
    secret = "timing-test-private-token"
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", secret)
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", secret)
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", secret)
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:8123")
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:8124")

    async def binding(*_):
        if failure == "binding":
            raise WorkspaceRuntimeBindingError("WORKSPACE_UNAVAILABLE")
        return SimpleNamespace(workspace_id=workspace_id, workspace_binding_version=1)

    async def thread(*_):
        if failure == "thread-metadata":
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_THREAD_UNAVAILABLE")
        return SimpleNamespace(metadata=await binding())

    async def inspect(*_, **__):
        if failure == "recovery-lease-store":
            raise WorkspaceRuntimeClientError("API_SERVER_UNAVAILABLE")
        return SimpleNamespace(reason=None, lease=None)

    @asynccontextmanager
    async def recovery():
        yield SimpleNamespace(inspect=inspect)

    monkeypatch.setattr(workspace_runtime, "get_runtime_binding", binding)
    monkeypatch.setattr(workspace_runtime.AgentRuntimeThreadClient, "get_workspace_thread", thread)
    monkeypatch.setattr(workspace_runtime, "_recovery_service", recovery)
    request = Request({
        "type": "http", "method": "GET", "path": "/readiness",
        "path_params": {"workspace_id": str(workspace_id)},
        "query_string": f"bindingVersion=1&threadId={thread_id}".encode(),
        "headers": [(b"authorization", f"Bearer {secret}".encode())],
    })
    await workspace_runtime.readiness(request)
    records = [record for record in caplog.records if record.name == "src.agent.workspace.read_timing"]
    stages = ["binding", "thread-metadata", "recovery-lease-store"]
    expected = stages if failure is None else stages[:stages.index(failure) + 1]
    assert [record.stage for record in records] == expected + ["readiness"]
    assert all(record.elapsed_ms >= 0 for record in records)
    for record in records:
        message = record.getMessage()
        assert "elapsed_ms=" in message
        assert all(value not in message for value in [secret, "127.0.0.1", "http://", str(thread_id), str(workspace_id)])


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["thread", "api"])
async def test_raw_request_timing_finally_does_not_log_exception_details(caplog, kind):
    from src.agent.workspace.types import WorkspaceRuntimeClientError

    caplog.set_level("DEBUG", logger="src.agent.workspace.read_timing")

    def fail(_):
        raise httpx.ReadTimeout("private-token http://127.0.0.1:8123")

    transport = httpx.MockTransport(fail)
    with pytest.raises(WorkspaceRuntimeClientError):
        if kind == "thread":
            await AgentRuntimeThreadClient(environment(), transport=transport)._request(uuid4())
        else:
            await ApiServerWorkspaceClient(environment(), transport=transport).list_unresolved_workspace_run_leases()
    records = [record for record in caplog.records if record.name == "src.agent.workspace.read_timing"]
    assert [record.stage for record in records] == [f"{kind}-request"]
    assert records[0].elapsed_ms >= 0
    assert "private-token" not in records[0].getMessage()
    assert "127.0.0.1" not in records[0].getMessage()
    assert records[0].exc_info is None
