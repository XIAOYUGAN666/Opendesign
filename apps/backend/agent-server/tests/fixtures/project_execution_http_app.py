from __future__ import annotations

from starlette.applications import Starlette
from starlette.routing import Route

from app.control_api.project_runtime import (
    abandon_session,
    abandon_changeset,
    cleanup_session,
    export_changeset,
    readiness,
    reconcile,
    recover_changeset,
    recover_session,
)


app = Starlette(
    routes=[
        Route("/project-runtime/reconcile", reconcile, methods=["POST"]),
        Route(
            "/project-runtime/projects/{project_id}/readiness",
            readiness,
            methods=["GET"],
        ),
        Route(
            "/project-runtime/projects/{project_id}/session/recover",
            recover_session,
            methods=["POST"],
        ),
        Route(
            "/project-runtime/projects/{project_id}/session/cleanup",
            cleanup_session,
            methods=["POST"],
        ),
        Route(
            "/project-runtime/projects/{project_id}/session/abandon",
            abandon_session,
            methods=["POST"],
        ),
        Route(
            "/project-runtime/projects/{project_id}/changesets/{changeset_id}/export",
            export_changeset,
            methods=["GET"],
        ),
        Route(
            "/project-runtime/projects/{project_id}/changesets/{changeset_id}/abandon",
            abandon_changeset,
            methods=["POST"],
        ),
        Route(
            "/project-runtime/projects/{project_id}/changesets/{changeset_id}/recover",
            recover_changeset,
            methods=["POST"],
        ),
    ]
)
