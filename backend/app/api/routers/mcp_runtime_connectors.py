from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.mcp_runtime.service import mcp_runtime_service

router = APIRouter(prefix="/api/mcp/connectors", tags=["mcp-connectors"])


class SecretRequest(BaseModel):
    key: str
    value: str


@router.get("")
def list_connectors() -> dict[str, Any]:
    service = mcp_runtime_service()
    return {"catalog_revision": service.catalog_revision(), "items": service.list_connectors()}


@router.get("/{connector_id}")
def get_connector(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().connector_view(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{connector_id}/secrets")
def save_secret(connector_id: str, request: SecretRequest) -> dict[str, Any]:
    try:
        return mcp_runtime_service().write_secret(connector_id, request.key, request.value)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{connector_id}/start")
def start_connector(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().start(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{connector_id}/stop")
def stop_connector(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().stop(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{connector_id}/restart")
def restart_connector(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().restart(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{connector_id}/discover")
async def discover_connector(connector_id: str) -> dict[str, Any]:
    try:
        return await mcp_runtime_service().discover(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{connector_id}/capabilities")
def connector_capabilities(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().capabilities(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{connector_id}/logs")
def connector_logs(
    connector_id: str,
    lines: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    try:
        return mcp_runtime_service().logs(connector_id, lines)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
