from __future__ import annotations

import argparse
import asyncio
from dataclasses import replace

from starlette.middleware import Middleware

from app.integrations.dlubal.rfem_mcp_server.app_factory import create_app
from app.integrations.dlubal.rfem_mcp_server.logging_config import setup_logging
from app.integrations.dlubal.rfem_mcp_server.rate_limit import RateLimitMiddleware
from app.integrations.dlubal.rfem_mcp_server.security.auth import InternalBearerAuthMiddleware
from app.integrations.dlubal.rfem_mcp_server.settings import RFEMServerSettings


def parse_args(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="OpenDesign RFEM MCP Server")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--transport", choices=["http", "streamable-http", "sse"], default=None)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--key-name", default=None)
    parser.add_argument("--rfem-exe", default=None)
    parser.add_argument("--require-auth", action="store_true")
    parser.add_argument("--internal-token", default=None)
    parser.add_argument("--lock-wait-seconds", type=float, default=None)
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], default=None)
    parser.add_argument("--enable-script-tool", action="store_true")
    args, _unknown = parser.parse_known_args(argv)
    return args


def settings_from_args(args) -> RFEMServerSettings:
    base = RFEMServerSettings.from_env()
    return replace(
        base,
        host=args.host or base.host,
        port=args.port or base.port,
        transport=args.transport or base.transport,
        api_key=args.api_key if args.api_key is not None else base.api_key,
        api_key_name=args.key_name or base.api_key_name,
        rfem_exe=args.rfem_exe or base.rfem_exe,
        require_auth=bool(args.require_auth or base.require_auth),
        internal_token=(
            args.internal_token if args.internal_token is not None else base.internal_token
        ),
        lock_wait_timeout_seconds=(
            args.lock_wait_seconds
            if args.lock_wait_seconds is not None
            else base.lock_wait_timeout_seconds
        ),
        log_level=args.log_level or base.log_level,
        enable_script_tool=bool(args.enable_script_tool or base.enable_script_tool),
    )


def build_http_middleware(settings: RFEMServerSettings) -> list[Middleware]:
    middleware: list[Middleware] = []
    if settings.require_auth:
        token = getattr(settings, "internal_token", None)
        if token is None:
            legacy_keys = tuple(getattr(settings, "allowed_client_keys", ()) or ())
            token = legacy_keys[0] if legacy_keys else None
        middleware.append(
            Middleware(
                InternalBearerAuthMiddleware,
                token=token,
                require_auth=True,
            )
        )
    rate_limit_rpm = getattr(settings, "rate_limit_rpm", None)
    if rate_limit_rpm:
        middleware.append(
            Middleware(RateLimitMiddleware, requests_per_minute=rate_limit_rpm)
        )
    return middleware


async def run_server(
    *,
    settings: RFEMServerSettings,
    application_cls: type | None = None,
):
    setup_logging(settings.log_level, True)
    mcp = create_app(settings=settings, application_cls=application_cls)
    await mcp.run_async(
        transport=settings.transport,
        host=settings.host,
        port=settings.port,
        path=settings.path,
        middleware=build_http_middleware(settings),
        log_level=settings.log_level.lower(),
    )
    return mcp


async def main(argv: list[str] | None = None) -> None:
    await run_server(settings=settings_from_args(parse_args(argv)))


if __name__ == "__main__":
    asyncio.run(main())
