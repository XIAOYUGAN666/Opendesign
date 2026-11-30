from __future__ import annotations

import io
import json
from uuid import UUID
from zipfile import ZIP_STORED, ZipFile

from langgraph_sdk import Auth
from src.agent.runtime.run_config import GRAPH_SCHEMA_VERSION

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
_state_by_workspace: dict[UUID, str | None] = {}


# Official auth seam for test-owned Threads; production authorization has its own Server tests.
auth = Auth()

@auth.authenticate
async def authenticate(authorization: str | None):
    if authorization not in {f"Bearer {token}" for token in _UI_TOKENS}:
        raise Auth.exceptions.HTTPException(status_code=401, detail="Unauthorized")
    return {"identity": "browser-fixture"}

@auth.on
async def allow_fixture(ctx, value):
    return True

@auth.on.threads.create
async def create_fixture_thread(ctx, value):
    value.setdefault("metadata", {})["graph_schema_version"] = GRAPH_SCHEMA_VERSION
    return True

def _authorized(request: Request) -> bool:
    authorization = request.headers.get("authorization", "")
    return any(authorization == f"Bearer {token}" for token in _UI_TOKENS)


def _workspace_id(request: Request) -> UUID | None:
    try:
        return UUID(request.path_params["workspace_id"])
    except (KeyError, ValueError):
        return None


def _readiness_payload(workspace_id: UUID, binding_version: int) -> dict[str, object]:
    reason = _state_by_workspace.get(workspace_id)
    return {
        "schemaVersion": 1,
        "workspaceId": str(workspace_id),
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
        workspace_id = _workspace_id(request)
        binding_version = int(request.query_params["bindingVersion"])
        if workspace_id is None or binding_version <= 0:
            raise ValueError
    except (KeyError, ValueError):
        return JSONResponse({"error": {"category": "invalid_request"}}, status_code=422)
    return JSONResponse(_readiness_payload(workspace_id, binding_version))


async def set_fixture_state(request: Request) -> Response:
    """Test-only state seam selected by the browser Playwright configuration."""

    if not _authorized(request):
        return Response(status_code=403)
    workspace_id = _workspace_id(request)
    if workspace_id is None:
        return Response(status_code=422)
    try:
        payload = await request.json()
    except ValueError:
        return Response(status_code=422)
    reason = payload.get("reason") if isinstance(payload, dict) else object()
    if reason is not None and (
        not isinstance(reason, str)
        or reason not in _ACTIONABLE_REASONS | {"WORKSPACE_BUSY"}
    ):
        return Response(status_code=422)
    _state_by_workspace[workspace_id] = reason
    return Response(status_code=204)


def _associated(request: Request) -> UUID | None:
    workspace_id = _workspace_id(request)
    try:
        changeset_id = UUID(request.path_params["changeset_id"])
    except (KeyError, ValueError):
        return None
    if workspace_id is None or changeset_id != _CHANGESET_ID:
        return None
    if _state_by_workspace.get(workspace_id) not in _ACTIONABLE_REASONS:
        return None
    return workspace_id


async def export_changeset(request: Request) -> Response:
    if not _authorized(request):
        return Response(status_code=403)
    workspace_id = _associated(request)
    if workspace_id is None:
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
    workspace_id = _associated(request)
    if workspace_id is None:
        return Response(status_code=404)
    _state_by_workspace[workspace_id] = None
    return Response(status_code=204)


async def task_end_state(request: Request) -> Response:
    """No accepted end intent exists in this presentation-only fixture.

    Production owner continuation is exercised by task_end_browser_agent instead.
    This route neither ends a graph nor fabricates engineering settlement.
    """
    from src.interfaces.langgraph.thread_execution_contract import EndTaskStateV1

    if not _authorized(request):
        return Response(status_code=403)
    try:
        thread_id = str(UUID(request.path_params["thread_id"]))
    except ValueError:
        return Response(status_code=422)
    value = EndTaskStateV1(threadId=thread_id, result=None, continuation=None)
    return JSONResponse(value.model_dump(mode="json"))


app = Starlette(
    routes=[
        Route("/threads/{thread_id}/execution/end", task_end_state, methods=["GET"]),
        Route(
            "/workspace-runtime/workspaces/{workspace_id}/readiness",
            readiness,
            methods=["GET"],
        ),
        Route(
            "/_fixture/workspace-runtime/workspaces/{workspace_id}/state",
            set_fixture_state,
            methods=["POST"],
        ),
        Route(
            "/workspace-runtime/workspaces/{workspace_id}/changesets/{changeset_id}/export",
            export_changeset,
            methods=["GET"],
        ),
        Route(
            "/workspace-runtime/workspaces/{workspace_id}/changesets/{changeset_id}/abandon",
            clear_actionable_state,
            methods=["POST"],
        ),
        Route(
            "/workspace-runtime/workspaces/{workspace_id}/changesets/{changeset_id}/recover",
            clear_actionable_state,
            methods=["POST"],
        ),
    ]
)
