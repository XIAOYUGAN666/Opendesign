from __future__ import annotations

from src.agent.execution.backend import NativeWorkspaceScope
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.workspace.middleware.middleware import WorkspaceSessionMiddleware


def create_workspace_session_middleware(
    session: NativeWorkspaceScope, effective_run_context: EffectiveRunContext | None
) -> WorkspaceSessionMiddleware:
    return WorkspaceSessionMiddleware(session, effective_run_context)
