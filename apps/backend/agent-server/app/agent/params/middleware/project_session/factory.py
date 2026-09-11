from __future__ import annotations

from app.agent.params.middleware.project_session.middleware import ProjectSessionMiddleware


def create_project_session_middleware(session: object) -> ProjectSessionMiddleware:
    return ProjectSessionMiddleware(session)
