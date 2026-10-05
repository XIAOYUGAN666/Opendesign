from __future__ import annotations

from app.agent.params.middleware.workspace_session.middleware import WorkspaceSessionMiddleware


def create_workspace_session_middleware(
    session: object, effective_run_context: object | None = None
) -> WorkspaceSessionMiddleware:
    return WorkspaceSessionMiddleware(session, effective_run_context)
