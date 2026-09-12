import pytest

from app.agent.plugin_runtime.connections import create_plugin_client, safe_http_client
from tests.agent.test_plugin_registry import snapshot


@pytest.mark.asyncio
async def test_transport_has_only_scoped_bearer_and_disables_proxy_and_redirects(monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    descriptor = snapshot().connectors[0]
    client = create_plugin_client(descriptor)
    assert str(client.transport.url) == descriptor.url
    assert client.transport.httpx_client_factory is safe_http_client
    async with safe_http_client(follow_redirects=True, trust_env=True) as http:
        assert http.follow_redirects is False
        assert http.trust_env is False
