from __future__ import annotations

import os
from secrets import compare_digest

from langgraph_sdk import Auth
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


auth = Auth()


@auth.authenticate
async def authenticate(authorization: str | None = None) -> Auth.types.MinimalUserDict:
    supplied = authorization.removeprefix("Bearer ") if authorization else ""
    expected = os.environ.get("PHASE3_RUNTIME_TOKEN", "")
    if expected and compare_digest(supplied, expected):
        return {"identity": "phase3-runtime", "permissions": ["probe:read"]}
    raise Auth.exceptions.HTTPException(status_code=401, detail="Unauthorized")


async def probe(_: Request) -> JSONResponse:
    return JSONResponse({"authenticated": True})


app = Starlette(routes=[Route("/phase3/probe", probe, methods=["POST"])])
