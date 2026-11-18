"""Plugin installation and management operation routes."""

import asyncio
from typing import Literal

from pydantic import BaseModel, ConfigDict
from typing_extensions import TypedDict

from app.agent.plugin_runtime.install.download import DownloadStatus

from .common import _body, _runtime


class OperationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal["install", "update", "uninstall"]
    version: str | None = None
    previewId: str | None = None


class OperationAction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal["select", "continue", "retry", "cancel", "discard"]
    selectionRequestId: str | None = None
    optionId: str | None = None


class PluginOperationProgress(TypedDict, total=False):
    bytesCompleted: int
    bytesTotal: int | None
    downloadStatus: DownloadStatus
    message: str
    percent: int | float


class PluginOperationView(BaseModel):
    id: str
    pluginId: str
    version: str
    action: Literal["install", "update", "uninstall"]
    stage: Literal["download", "commit", "install", "prepare", "enable", "uninstall"]
    state: Literal["running", "selection", "completed", "failed", "cancelled", "discarded"]
    discarding: bool = False
    pauseRequested: bool = False
    versionSelected: bool = False
    result: dict | None = None
    progress: PluginOperationProgress | None = None


class PluginDiagnostic(BaseModel):
    type: Literal["unsupported", "completed", "failed"]
    reason: str | None = None
    message: str | None = None


def _operation_view(record):
    return PluginOperationView.model_validate({"id": record["id"], "pluginId": record["release"]["package_id"],
            "version": record["release"]["version"], "action": record["action"],
            "stage": record["stage"], "state": record["state"], "discarding": record.get("discarding", False), "result": record.get("result"),
            "progress": record.get("progress"), "pauseRequested": record.get("pauseRequested", False),
            "versionSelected": record.get("versionSelected", False)}).model_dump()


async def operations(request):
    body = await _body(request, OperationRequest)
    runtime = _runtime(request)
    return _operation_view(await runtime.operations.start(
        request.path_params["pluginId"], body.action, body.version, body.previewId,
    ))


async def preview(request):
    return await _runtime(request).operations.preview_uninstall(request.path_params["pluginId"])


async def diagnose(request):
    result = await _runtime(request).operations.diagnose(request.path_params["pluginId"])
    return PluginDiagnostic.model_validate(result).model_dump() if result is not None else None


async def operation(request):
    return _operation_view(await asyncio.to_thread(_runtime(request).operations.read, request.path_params["operationId"]))


async def action(request):
    body = await _body(request, OperationAction)
    manager = _runtime(request).operations
    identity = request.path_params["operationId"]
    if body.action == "cancel":
        return _operation_view(await manager.cancel(identity))
    if body.action == "discard":
        return _operation_view(await manager.discard(identity))
    return _operation_view(await manager.resume(identity, body.selectionRequestId, body.optionId))
