"""RFEM-only FastMCP composition; discovery never opens an engineering session."""

import json
import logging

from fastmcp import FastMCP
from starlette.middleware import Middleware

from dlubal_rfem_mcp import __version__
from dlubal_rfem_mcp.core.auth import GenerationTokenVerifier, LoopbackRequestGuard
from dlubal_rfem_mcp.core.config import StartupEnvelope
from dlubal_rfem_mcp.core.operation_control import OperationControl
from dlubal_rfem_mcp.core.rate_limit import RateLimitMiddleware
from dlubal_rfem_mcp.rfem.config import RFEMConfig
from dlubal_rfem_mcp.rfem.session import RFEMSession


def build_mcp(envelope: StartupEnvelope) -> FastMCP:
    from dlubal_rfem_mcp.rfem.tools import register_tools

    mcp = FastMCP(
        "dlubal-rfem-mcp",
        mask_error_details=True,
        auth=GenerationTokenVerifier(
            envelope.bearerToken.get_secret_value(),
            envelope.connectorInstanceId,
            envelope.generation,
        ),
    )
    config = RFEMConfig.from_envelope(envelope)
    session = RFEMSession(
        config.api_key.get_secret_value(),
        config.url,
        config.api_port,
        expected_build=envelope.software.build,
    )
    names = register_tools(mcp, session, config, control=OperationControl())

    @mcp.tool(
        description="Returns server health: installed products, running state, active tools, and auth status."
    )
    def health_check() -> str:
        running = False
        try:
            with session.connection() as app:
                app.get_application_info()
            running = True
        except Exception:
            logging.getLogger(__name__).debug("rfemUnavailable", exc_info=True)
        return json.dumps(
            {
                "version": __version__,
                "products": {"rfem": {"installed": True, "running": running}},
                "tools": [*names, "health_check"],
                "auth_required": True,
            },
            indent=2,
        )

    return mcp


def create_asgi_app(envelope: StartupEnvelope):
    return build_mcp(envelope).http_app(
        path="/mcp",
        transport="streamable-http",
        stateless_http=True,
        host_origin_protection=True,
        allowed_hosts=[f"127.0.0.1:{envelope.bind.port}"],
        allowed_origins=[],
        middleware=[
            Middleware(LoopbackRequestGuard, port=envelope.bind.port),
            Middleware(RateLimitMiddleware, requests_per_minute=120),
        ],
    )
