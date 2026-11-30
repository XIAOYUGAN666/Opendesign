from __future__ import annotations

from src.agent.workspace.middleware.middleware import WorkspaceSessionMiddleware


def create_workspace_session_middleware(
    session: object, effective_run_context: object | None = None
) -> WorkspaceSessionMiddleware:
    return WorkspaceSessionMiddleware(session, effective_run_context)
