from __future__ import annotations

from typing import Any

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.migrations.thread_project_bindings import (
    get_thread_project_migration_status,
    run_thread_project_migration,
)


def _identity(request: Request) -> str | None:
    user: Any = request.scope.get("user")
    identity = getattr(user, "identity", None)
    return str(identity) if identity is not None else None


async def trigger_thread_project_migration(request: Request) -> JSONResponse:
    if _identity(request) != "migration":
        return JSONResponse({"detail": "Forbidden"}, status_code=403)
    return JSONResponse(await run_thread_project_migration())


async def read_thread_project_migration_status(request: Request) -> JSONResponse:
    if _identity(request) != "ui":
        return JSONResponse({"detail": "Forbidden"}, status_code=403)
    return JSONResponse(await get_thread_project_migration_status())


app = Starlette(
    routes=[
        Route(
            "/application/migrations/thread-project-bindings",
            trigger_thread_project_migration,
            methods=["POST"],
        ),
        Route(
            "/application/migrations/thread-project-bindings",
            read_thread_project_migration_status,
            methods=["GET"],
        ),
    ]
)

