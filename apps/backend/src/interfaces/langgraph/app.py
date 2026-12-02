from __future__ import annotations

from starlette.applications import Starlette
from starlette.routing import Route
from src.interfaces.langgraph.routes.attachments import routes as attachment_routes
from src.interfaces.langgraph.routes.knowledge_search import routes as knowledge_search_routes

from src.interfaces.langgraph.routes.workspace_runtime import (
    abandon_changeset,
    export_changeset,
    readiness,
    reconcile,
    recover_changeset,
)
from src.interfaces.langgraph.routes.permission_profile import (
    get_application_permission_profile,
    reset_application_permission_profile,
    set_application_permission_profile,
    thread_permission_profile,
)
from src.interfaces.langgraph.approval_resume import ApprovalResumeMiddleware
from src.interfaces.langgraph.run_requests import RunRequestMiddleware
from src.interfaces.langgraph.routes.plugin_management import routes as plugin_management_routes
from src.interfaces.langgraph.routes.thread_execution import routes as thread_execution_routes
from src.interfaces.langgraph.routes.subagents import routes as subagent_routes
from src.interfaces.langgraph.lifespan import lifespan


app = Starlette(
    routes=[
        *plugin_management_routes,
        *thread_execution_routes,
        *subagent_routes,
        *attachment_routes,
        *knowledge_search_routes,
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
        Route(
            "/application/permission-profile/threads/{thread_id:uuid}",
            thread_permission_profile,
            methods=["GET", "PUT"],
        ),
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
    ],
    lifespan=lifespan,
)
app.add_middleware(ApprovalResumeMiddleware)
app.add_middleware(RunRequestMiddleware)
