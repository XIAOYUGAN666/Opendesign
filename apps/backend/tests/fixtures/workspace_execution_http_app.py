from __future__ import annotations

from starlette.applications import Starlette
from starlette.routing import Route

from src.interfaces.langgraph.routes.workspace_runtime import (
    abandon_changeset,
    export_changeset,
    readiness,
    reconcile,
    recover_changeset,
)
from src.interfaces.langgraph.run_requests import RunRequestMiddleware
from tests.fixtures.empty_plugin_runtime import lifespan


app = Starlette(
    lifespan=lifespan,
    routes=[
        Route("/workspace-runtime/reconcile", reconcile, methods=["POST"]),
        Route(
            "/workspace-runtime/workspaces/{workspace_id}/readiness",
            readiness,
            methods=["GET"],
        ),
        Route(
            "/workspace-runtime/workspaces/{workspace_id}/changesets/{changeset_id}/export",
            export_changeset,
            methods=["GET"],
        ),
        Route(
            "/workspace-runtime/workspaces/{workspace_id}/changesets/{changeset_id}/abandon",
            abandon_changeset,
            methods=["POST"],
        ),
        Route(
            "/workspace-runtime/workspaces/{workspace_id}/changesets/{changeset_id}/recover",
            recover_changeset,
            methods=["POST"],
        ),
    ]
)
app.add_middleware(RunRequestMiddleware)
