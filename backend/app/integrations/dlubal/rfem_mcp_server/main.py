from __future__ import annotations

import argparse
import asyncio
from dataclasses import replace

from starlette.middleware import Middleware

from app.integrations.dlubal.rfem_mcp_server.auth import APIKeyAuthMiddleware
from app.integrations.dlubal.rfem_mcp_server.config import (
    RFEMServerSettings,
    parse_client_keys,
    settings_from_env,
)
from app.integrations.dlubal.rfem_mcp_server.logging_config import setup_logging
from app.integrations.dlubal.rfem_mcp_server.rate_limit import RateLimitMiddleware
from app.integrations.dlubal.rfem_mcp_server.server import create_app


def parse_args(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="OpenDesign RFEM MCP Server")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--transport", choices=["http", "streamable-http", "sse"], default=None)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--key-name", default=None)
    parser.add_argument("--config-path", default=None)
    parser.add_argument("--rfem-exe", default=None)
    parser.add_argument("--require-auth", action="store_true")
    parser.add_argument("--allowed-client-key", action="append", default=None)
    parser.add_argument("--rate-limit", type=int, default=None)
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], default=None)
    parser.add_argument("--plain-logs", action="store_true")
    parser.add_argument("--enable-script-tool", action="store_true")
    args, _unknown = parser.parse_known_args(argv)
    return args


def settings_from_args(args) -> RFEMServerSettings:
    base = settings_from_env()
    return replace(
        base,
        host=args.host or base.host,
        port=args.port or base.port,
        transport=args.transport or base.transport,
        api_key=args.api_key if args.api_key is not None else base.api_key,
        api_key_name=args.key_name or base.api_key_name,
        config_path=args.config_path if args.config_path is not None else base.config_path,
        rfem_exe=args.rfem_exe or base.rfem_exe,
        require_auth=bool(args.require_auth or base.require_auth),
        allowed_client_keys=parse_client_keys(args.allowed_client_key)
        or base.allowed_client_keys,
        rate_limit_rpm=args.rate_limit if args.rate_limit is not None else base.rate_limit_rpm,
        log_level=args.log_level or base.log_level,
        log_json=False if args.plain_logs else base.log_json,
        enable_script_tool=bool(args.enable_script_tool or base.enable_script_tool),
    )


def build_http_middleware(settings: RFEMServerSettings) -> list[Middleware]:
    middleware: list[Middleware] = []
    if settings.require_auth:
        middleware.append(
            Middleware(
                APIKeyAuthMiddleware,
                allowed_keys=set(settings.allowed_client_keys),
                require_auth=True,
            )
        )
    if settings.rate_limit_rpm:
        middleware.append(
            Middleware(RateLimitMiddleware, requests_per_minute=settings.rate_limit_rpm)
        )
    return middleware


async def run_server(
    *,
    settings: RFEMServerSettings,
    application_cls: type | None = None,
):
    settings = settings.with_resolved_api_key().validate_auth_settings()
    setup_logging(settings.log_level, settings.log_json)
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
