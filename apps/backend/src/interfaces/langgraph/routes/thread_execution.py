from __future__ import annotations

from uuid import UUID

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from src.interfaces.langgraph.thread_execution_contract import EndTaskRequestV1, EndTaskResultV1, EndTaskStateV1
from src.interfaces.langgraph.routes.plugin_management.common import _body, authorize


async def end_task(request: Request) -> JSONResponse:
    if (denied := authorize(request, "ui")) is not None:
        return denied
    from src.agent.approvals.state_client import ApprovalStateError
    from src.agent.plugins.errors import PluginRuntimeError
    from src.interfaces.langgraph.approval_resume import (
        ApprovalResumeError,
        _status_for,
        get_approval_resume_coordinator,
    )
    from src.interfaces.langgraph.auth import (
        _bound_thread_metadata,
        _require_execution_version,
        _revalidate_binding,
    )

    try:
        value = await _body(request, EndTaskRequestV1)
        if value.threadId != request.path_params["thread_id"]:
            raise PluginRuntimeError("invalidRequest")
        thread_id = UUID(value.threadId)
        metadata, binding = await _bound_thread_metadata(thread_id)
        _require_execution_version(metadata)
        await _revalidate_binding(binding)
        result = await get_approval_resume_coordinator().end_task(value)
        return JSONResponse(EndTaskResultV1.model_validate(result).model_dump(mode="json"))
    except (ValueError, PluginRuntimeError) as error:
        category = error.category if isinstance(error, PluginRuntimeError) else "invalidRequest"
        return JSONResponse({"error": {"category": category}}, 422 if category == "invalidRequest" else 409)
    except (ApprovalResumeError, ApprovalStateError) as error:
        return JSONResponse(
            {"error": {"category": error.category}},
            status_code=_status_for(error.category),
        )


async def end_task_state(request: Request) -> JSONResponse:
    if (denied := authorize(request, "ui")) is not None:
        return denied
    from src.agent.plugins.errors import PluginRuntimeError
    from src.agent.approvals.state_client import ApprovalStateError
    from src.interfaces.langgraph.approval_resume import (
        ApprovalResumeError,
        _status_for,
        get_approval_resume_coordinator,
    )
    from src.interfaces.langgraph.auth import (
        _bound_thread_metadata,
        _require_execution_version,
        _revalidate_binding,
    )

    try:
        raw_thread = request.path_params["thread_id"]
        try:
            thread_id = UUID(raw_thread)
        except ValueError as error:
            raise PluginRuntimeError("invalidRequest") from error
        if str(thread_id) != raw_thread:
            raise PluginRuntimeError("invalidRequest")
        metadata, binding = await _bound_thread_metadata(thread_id)
        _require_execution_version(metadata)
        await _revalidate_binding(binding)
        state = await get_approval_resume_coordinator().read_end_state(thread_id)
        return JSONResponse(EndTaskStateV1.model_validate(state).model_dump(mode="json"))
    except (ValueError, PluginRuntimeError) as error:
        category = error.category if isinstance(error, PluginRuntimeError) else "invalidRequest"
        return JSONResponse({"error": {"category": category}}, 422 if category == "invalidRequest" else 409)
    except (ApprovalResumeError, ApprovalStateError) as error:
        return JSONResponse(
            {"error": {"category": error.category}},
            status_code=_status_for(error.category),
        )


routes = [
    Route("/threads/{thread_id}/execution/end", end_task, methods=["POST"]),
    Route("/threads/{thread_id}/execution/end", end_task_state, methods=["GET"]),
]
