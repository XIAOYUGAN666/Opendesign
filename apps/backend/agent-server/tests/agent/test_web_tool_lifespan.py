import asyncio
import pytest


@pytest.mark.asyncio
async def test_lifespan_shares_client_with_separate_task():
    from app.agent.params.tools.client import web_tool_client_lifespan, borrow_web_client
    async with web_tool_client_lifespan():
        async with borrow_web_client() as first:
            async def child():
                async with borrow_web_client() as second:
                    return second._http
            assert await asyncio.create_task(child(), context=__import__("contextvars").Context()) is first._http
    assert first._http.is_closed

@pytest.mark.asyncio
async def test_lifespan_closes_client_after_cancel(monkeypatch):
    import httpx
    from app.agent.params.tools import client as client_module
    created = []
    def make_client():
        client = httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(200)), trust_env=False)
        created.append(client)
        return client
    monkeypatch.setattr(client_module, "_new_web_http_client", make_client)
    async def owner():
        async with client_module.web_tool_client_lifespan():
            await asyncio.Event().wait()
    task = asyncio.create_task(owner())
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert len(created) == 1 and created[0].is_closed
    async with client_module.borrow_web_client() as standalone:
        assert standalone._http is not created[0]
    assert standalone._http.is_closed


@pytest.mark.asyncio
async def test_app_lifespan_borrows_same_client_from_request_task(monkeypatch):
    import contextvars
    import importlib
    from app.agent.params.tools.client import borrow_web_client
    module = importlib.import_module("app.control_api.app")
    class Owner:
        @classmethod
        def acquire(cls, path):
            return cls()
        def release(self):
            pass
    async def inspection():
        return None
    monkeypatch.setattr(module.os, "environ", {})
    monkeypatch.setattr(module, "AgentSandboxOwnerLock", Owner)
    monkeypatch.setattr(module, "get_inspection_graph", inspection)
    monkeypatch.setattr(module, "get_skill_runtime_registry", lambda: None)
    async with module.app.router.lifespan_context(module.app):
        async with borrow_web_client() as first:
            async def request_task():
                async with borrow_web_client() as borrowed:
                    return borrowed._http
            other = await asyncio.create_task(request_task(), context=contextvars.Context())
            assert other is first._http
    assert first._http.is_closed

@pytest.mark.asyncio
async def test_client_transport_disables_environment_proxy_redirects_and_retries():
    import ssl
    from app.agent.params.tools.client import _new_web_http_client
    async with _new_web_http_client() as client:
        assert client.trust_env is False
        assert client.follow_redirects is False
        assert client._transport._pool._retries == 0
        assert client._transport._pool._ssl_context.verify_mode == ssl.CERT_REQUIRED


@pytest.mark.asyncio
async def test_lifespan_never_borrows_client_from_another_event_loop():
    from app.agent.params.tools.client import web_tool_client_lifespan, borrow_web_client
    async with web_tool_client_lifespan():
        async with borrow_web_client() as first:
            async def separate():
                async with borrow_web_client() as other:
                    assert other._http is not first._http
                    client = other._http
                assert client.is_closed
            await asyncio.to_thread(asyncio.run, separate())
            assert not first._http.is_closed
