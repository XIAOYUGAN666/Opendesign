from __future__ import annotations

from typing import Any

import httpx2
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport

from app.agent.plugin_runtime.types import ConnectorDescriptorV1, ConnectorDescriptorV2


def safe_http_client(**kwargs: Any) -> httpx2.AsyncClient:
    # FastMCP's factory call supplies follow_redirects=True: override explicitly.
    kwargs["follow_redirects"] = False
    kwargs["trust_env"] = False
    kwargs.setdefault("timeout", httpx2.Timeout(10.0, read=150.0))
    return httpx2.AsyncClient(**kwargs)


def create_plugin_client(descriptor: ConnectorDescriptorV1 | ConnectorDescriptorV2) -> Client:
    transport = StreamableHttpTransport(
        descriptor.url,
        auth=descriptor.bearerToken.get_secret_value(),
        httpx_client_factory=safe_http_client,
    )
    return Client(transport)
