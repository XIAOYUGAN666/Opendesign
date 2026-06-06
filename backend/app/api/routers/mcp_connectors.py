from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.mcp_connectors.service import ConnectorService, connector_service

router = APIRouter(prefix="/api/mcp/connectors", tags=["mcp-connectors"])


class ConnectorUpdateRequest(BaseModel):
    host: str | None = None
    port: int | None = Field(default=None, ge=1, le=65535)
    python: str | None = None
    key_name: str | None = None
    enable_script_tool: bool | None = None


class ConnectorSecretRequest(BaseModel):
    key_name: str = "default"
    api_key: str


def _service() -> ConnectorService:
    return connector_service()


@router.get("")
def list_connectors() -> dict[str, Any]:
    return {"items": _service().list_connectors()}


@router.get("/{connector_id}")
def get_connector(connector_id: str) -> dict[str, Any]:
    try:
        return _service().get_connector(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Connector not found.") from exc


@router.post("/{connector_id}/enable")
def enable_connector(
    connector_id: str,
    request: ConnectorUpdateRequest | None = None,
) -> dict[str, Any]:
    try:
        return _service().enable(
            connector_id,
            request.model_dump(exclude_none=True) if request else {},
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Connector not found.") from exc


@router.post("/{connector_id}/disable")
def disable_connector(connector_id: str) -> dict[str, Any]:
    try:
        return _service().disable(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Connector not found.") from exc


@router.post("/{connector_id}/start")
def start_connector(connector_id: str) -> dict[str, Any]:
    try:
        return _service().start(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Connector not found.") from exc


@router.post("/{connector_id}/stop")
def stop_connector(connector_id: str) -> dict[str, Any]:
    try:
        return _service().stop(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Connector not found.") from exc


@router.post("/{connector_id}/restart")
def restart_connector(connector_id: str) -> dict[str, Any]:
    try:
        return _service().restart(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Connector not found.") from exc


@router.post("/{connector_id}/secrets")
def save_connector_secret(
    connector_id: str,
    request: ConnectorSecretRequest,
) -> dict[str, Any]:
    try:
        return _service().write_secret(
            connector_id,
            key_name=request.key_name,
            api_key=request.api_key,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Connector not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{connector_id}/tools")
async def list_connector_tools(connector_id: str) -> dict[str, Any]:
    try:
        tools = await _service().discover_tools(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Connector not found.") from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"items": tools}

