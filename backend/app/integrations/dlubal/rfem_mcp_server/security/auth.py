from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


class InternalBearerAuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, *, token: str | None, require_auth: bool = True) -> None:
        super().__init__(app)
        self.token = token
        self.require_auth = require_auth

    async def dispatch(self, request: Request, call_next):
        if not self.require_auth:
            return await call_next(request)
        expected = f"Bearer {self.token}" if self.token else ""
        supplied = request.headers.get("Authorization", "")
        if not expected:
            return JSONResponse(
                {"detail": "RFEM MCP auth token is not configured."},
                status_code=500,
            )
        if supplied != expected:
            return JSONResponse({"detail": "Invalid RFEM MCP token."}, status_code=401)
        return await call_next(request)
