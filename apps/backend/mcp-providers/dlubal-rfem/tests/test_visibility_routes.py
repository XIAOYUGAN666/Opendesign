from __future__ import annotations

import httpx
import pytest

from dlubal_rfem_mcp.server import create_app


def asgi_client(app):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app.http_app(path="/mcp")),
        base_url="http://test",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["get", "post"])
async def test_retired_desktop_management_route_returns_404(method: str) -> None:
    app = create_app()

    async with asgi_client(app) as client:
        response = await client.request(
            method.upper(),
            "/opendesign/visibility/tools",
            json={"toolName": "run_rfem_script", "enabled": False},
        )

    assert response.status_code == 404
