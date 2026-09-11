from __future__ import annotations

import io
import json
from uuid import UUID
from zipfile import ZIP_STORED, ZipFile

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

_UI_TOKENS = frozenset(
    {"browser-development-access-token", "e2e-development-access-token"}
)
_CHANGESET_ID = UUID("33333333-3333-4333-8333-333333333333")
_ACTIONABLE_REASONS = frozenset(
    {"WORKSPACE_SYNC_CONFLICT", "WORKSPACE_APPLY_RECOVERY_REQUIRED"}
)
_state_by_project: dict[UUID, str | None] = {}


def _authorized(request: Request) -> bool:
    authorization = request.headers.get("authorization", "")
    return any(authorization == f"Bearer {token}" for token in _UI_TOKENS)


def _project_id(request: Request) -> UUID | None:
    try:
        return UUID(request.path_params["project_id"])
    except (KeyError, ValueError):
        return None


def _readiness_payload(project_id: UUID, binding_version: int) -> dict[str, object]:
    reason = _state_by_project.get(project_id)
    return {
        "schemaVersion": 1,
        "projectId": str(project_id),
        "workspaceBindingVersion": binding_version,
        "ready": reason is None,
        "reason": reason,
        "occupiedThreadId": None,
        "changeSetId": str(_CHANGESET_ID) if reason in _ACTIONABLE_REASONS else None,
        "expiresAt": None,
    }


async def readiness(request: Request) -> JSONResponse:
    if not _authorized(request):
        return JSONResponse({"error": {"category": "forbidden"}}, status_code=403)
    try:
        project_id = _project_id(request)
        binding_version = int(request.query_params["bindingVersion"])
        if project_id is None or binding_version <= 0:
            raise ValueError
    except (KeyError, ValueError):
        return JSONResponse({"error": {"category": "invalid_request"}}, status_code=422)
    return JSONResponse(_readiness_payload(project_id, binding_version))


async def set_fixture_state(request: Request) -> Response:
    """Test-only state seam selected by the browser Playwright configuration."""

    if not _authorized(request):
        return Response(status_code=403)
    project_id = _project_id(request)
    if project_id is None:
        return Response(status_code=422)
    try:
        payload = await request.json()
    except ValueError:
        return Response(status_code=422)
    reason = payload.get("reason") if isinstance(payload, dict) else object()
    if reason is not None and (
        not isinstance(reason, str)
        or reason not in _ACTIONABLE_REASONS | {"PROJECT_WORKSPACE_BUSY"}
    ):
        return Response(status_code=422)
    _state_by_project[project_id] = reason
    return Response(status_code=204)


def _associated(request: Request) -> UUID | None:
    project_id = _project_id(request)
    try:
        changeset_id = UUID(request.path_params["changeset_id"])
    except (KeyError, ValueError):
        return None
    if project_id is None or changeset_id != _CHANGESET_ID:
        return None
    if _state_by_project.get(project_id) not in _ACTIONABLE_REASONS:
        return None
    return project_id


async def export_changeset(request: Request) -> Response:
    if not _authorized(request):
        return Response(status_code=403)
    project_id = _associated(request)
    if project_id is None:
        return Response(status_code=404)
    archive = io.BytesIO()
    with ZipFile(archive, mode="w", compression=ZIP_STORED) as output:
        output.writestr(
            "changeset.json",
            json.dumps(
                {
                    "schemaVersion": 1,
                    "changesetId": str(_CHANGESET_ID),
                    "operations": [],
                },
                separators=(",", ":"),
            ).encode("utf-8"),
        )
    content = archive.getvalue()
    return Response(
        content,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="workspace-changeset-{_CHANGESET_ID}.zip"',
            "Content-Length": str(len(content)),
        },
    )


async def clear_actionable_state(request: Request) -> Response:
    if not _authorized(request):
        return Response(status_code=403)
    project_id = _associated(request)
    if project_id is None:
        return Response(status_code=404)
    _state_by_project[project_id] = None
    return Response(status_code=204)


app = Starlette(
    routes=[
        Route(
            "/project-runtime/projects/{project_id}/readiness",
            readiness,
            methods=["GET"],
        ),
        Route(
            "/_fixture/project-runtime/projects/{project_id}/state",
            set_fixture_state,
            methods=["POST"],
        ),
        Route(
            "/project-runtime/projects/{project_id}/changesets/{changeset_id}/export",
            export_changeset,
            methods=["GET"],
        ),
        Route(
            "/project-runtime/projects/{project_id}/changesets/{changeset_id}/abandon",
            clear_actionable_state,
            methods=["POST"],
        ),
        Route(
            "/project-runtime/projects/{project_id}/changesets/{changeset_id}/recover",
            clear_actionable_state,
            methods=["POST"],
        ),
    ]
)
