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


def test_v2_rejects_remote_stdio_query_and_headers_without_transport_fallback():
    from pydantic import ValidationError

    from app.agent.plugin_runtime.types import ConnectorDescriptorV2
    from tests.agent.test_plugin_discovery import v2_descriptor

    candidate = v2_descriptor()
    payload = {**candidate.model_dump(), "bearerToken": candidate.bearerToken}
    for update in (
        {"url": "https://example.com/mcp"},
        {"url": "http://127.0.0.1:8765/mcp?token=anything"},
        {"headers": {}},
        {"command": "python"},
        {"transport": "stdio"},
    ):
        with pytest.raises(ValidationError):
            ConnectorDescriptorV2.model_validate({**payload, **update})
    client = create_plugin_client(candidate)
    assert str(client.transport.url) == candidate.url
    assert client.transport.httpx_client_factory is safe_http_client
