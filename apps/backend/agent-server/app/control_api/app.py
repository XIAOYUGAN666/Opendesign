from __future__ import annotations

from starlette.applications import Starlette
from starlette.routing import Route

from app.control_api.project_runtime import (
    abandon_changeset,
    abandon_session,
    cleanup_session,
    export_changeset,
    readiness,
    reconcile,
    recover_changeset,
    recover_session,
)
from app.control_api.permission_profile import (
    get_application_permission_profile,
    reset_application_permission_profile,
    set_application_permission_profile,
)
from app.security.approval_resume import ApprovalResumeMiddleware
from app.control_api.plugin_runtime import routes as plugin_runtime_routes

app = Starlette(
    routes=[
        *plugin_runtime_routes,
        Route(
            "/application/permission-profile",
            get_application_permission_profile,
            methods=["GET"],
        ),
        Route(
            "/application/permission-profile",
            set_application_permission_profile,
            methods=["PUT"],
        ),
        Route(
            "/application/permission-profile/reset",
            reset_application_permission_profile,
            methods=["POST"],
        ),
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
app.add_middleware(ApprovalResumeMiddleware)
