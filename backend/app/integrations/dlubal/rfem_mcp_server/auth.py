from __future__ import annotations

import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger("opendesign.rfem_mcp.auth")


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, allowed_keys: set[str], require_auth: bool = True):
        super().__init__(app)
        self.allowed_keys = allowed_keys
        self.require_auth = require_auth

    async def dispatch(self, request: Request, call_next):
        if request.url.path in {"/health", "/favicon.ico"}:
            return await call_next(request)

        if not self.require_auth:
            request.state.api_key = "anonymous"
            return await call_next(request)

        api_key = self._extract_api_key(request)
        if not api_key:
            logger.warning("RFEM MCP request missing client API key")
            return JSONResponse(
                status_code=401,
                content={
                    "error": "Missing Authorization header. Use: Authorization: Bearer <client-key>"
                },
            )
        if api_key not in self.allowed_keys:
            logger.warning("RFEM MCP request used an invalid client API key")
            return JSONResponse(status_code=403, content={"error": "Invalid API key."})

        request.state.api_key = api_key
        return await call_next(request)

    @staticmethod
    def _extract_api_key(request: Request) -> str | None:
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            return auth_header[7:].strip()
        query_key = request.query_params.get("api_key")
        return query_key.strip() if query_key else None
