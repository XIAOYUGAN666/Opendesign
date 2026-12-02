from __future__ import annotations

import json
from uuid import UUID

import httpx
from langgraph_sdk import Auth
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from src.agent.subagents.collaboration.tasks import SteerError
from src.interfaces.langgraph.routes.plugin_management.common import _body, authorize
from src.interfaces.langgraph.thread_execution_contract import (
    EndTaskRequestV1,
    EndTaskResultV1,
    EndTaskStateV1,
    RootPauseRequest,
    RootPauseState,
    SteerInput,
    SteerReceipt,
    UserInputSteerReceipt,
    UserInputSteerRequest,
)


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
    from src.agent.approvals.state_client import ApprovalStateError
    from src.agent.plugins.errors import PluginRuntimeError
    from src.interfaces.langgraph.approval_resume import (
        ApprovalResumeError,
        _status_for,
        get_approval_resume_coordinator,
    )
    from src.interfaces.langgraph.auth import (
        _bound_thread_metadata,
        _read_thread_metadata,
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
        state = await get_approval_resume_coordinator().read_end_state(thread_id)
        if state.result is None:
            # The same authorized history read also supports pre-binding Threads.
            await _read_thread_metadata(thread_id)
        else:
            metadata, binding = await _bound_thread_metadata(thread_id)
            _require_execution_version(metadata)
            await _revalidate_binding(binding)
        return JSONResponse(EndTaskStateV1.model_validate(state).model_dump(mode="json"))
    except Auth.exceptions.HTTPException as error:
        return JSONResponse({"detail": error.detail}, status_code=error.status_code)
    except (ValueError, PluginRuntimeError) as error:
        category = error.category if isinstance(error, PluginRuntimeError) else "invalidRequest"
        return JSONResponse({"error": {"category": category}}, 422 if category == "invalidRequest" else 409)
    except (ApprovalResumeError, ApprovalStateError) as error:
        return JSONResponse(
            {"error": {"category": error.category}},
            status_code=_status_for(error.category),
        )


async def root_pause(request: Request) -> JSONResponse:
    if (denied := authorize(request, "ui")) is not None:
        return denied
    from src.agent.plugins.errors import PluginRuntimeError
    from src.agent.subagents.collaboration.service import child_client
    from src.agent.subagents.collaboration.tasks import TaskRepository, TurnKey
    from src.interfaces.langgraph.auth import (
        _bound_thread_metadata,
        _require_execution_version,
        _revalidate_binding,
    )

    try:
        raw_thread = request.path_params["thread_id"]
        raw_turn = request.path_params["logical_turn_id"]
        thread, logical_id = UUID(raw_thread), UUID(raw_turn)
        if str(thread) != raw_thread or str(logical_id) != raw_turn:
            raise ValueError("invalidRequest")
        metadata, binding = await _bound_thread_metadata(thread)
        _require_execution_version(metadata)
        await _revalidate_binding(binding)
        turn = TurnKey(thread, logical_id)
        async with child_client() as client:
            repository = TaskRepository.configured(client.store)
            if repository is None:
                state = None
            elif request.method == "POST":
                value = await _body(request, RootPauseRequest)
                run = await client.runs.get(raw_thread, value.transportRunId)
                state = (
                    await repository.set_root_pause(turn, UUID(value.transportRunId), value.paused)
                    if run.get("status") == "running" else None
                )
            else:
                state = await repository.root_pause_state(turn)
        if state is None:
            return JSONResponse({"error": {"category": "pauseUnavailable"}}, 409)
        return JSONResponse(RootPauseState(
            threadId=raw_thread, logicalTurnId=raw_turn, state=state,
        ).model_dump(mode="json"))
    except ValueError:
        return JSONResponse({"error": {"category": "invalidRequest"}}, 422)
    except PluginRuntimeError as error:
        return JSONResponse({"error": {"category": error.category}}, 409)
    except (httpx.HTTPError, TimeoutError):
        return JSONResponse({"error": {"category": "pauseUnavailable"}}, 409)


async def steer(request: Request) -> JSONResponse:
    if (denied := authorize(request, "ui")) is not None:
        return denied
    from src.agent.plugins.errors import PluginRuntimeError
    from src.agent.subagents.collaboration.service import SubagentService, child_client
    from src.agent.subagents.collaboration.tasks import TaskRepository, TurnKey
    from src.interfaces.langgraph.auth import _bound_thread_metadata, _require_execution_version, _revalidate_binding

    try:
        raw_thread = request.path_params["thread_id"]
        thread = UUID(raw_thread)
        if str(thread) != raw_thread:
            raise ValueError("invalidRequest")
        value = (await _body(request, SteerInput)).root
        metadata, binding = await _bound_thread_metadata(thread)
        _require_execution_version(metadata)
        await _revalidate_binding(binding)
        async with child_client() as client:
            repository = TaskRepository.configured(client.store)
            agent = await repository.agent_for_thread(thread) if repository is not None else None
            if agent is None or not agent.path.is_root:
                raise SteerError("steerUnavailable")
            turn = TurnKey(thread, UUID(value.expectedLogicalTurnId))
            service = SubagentService(repository, client)
            if isinstance(value, UserInputSteerRequest):
                body = await _user_input_reply_body(thread, turn.logical_turn_id, value)
                await service.user_input_reply(agent, turn, UUID(value.requestId), body)
                return JSONResponse(UserInputSteerReceipt(
                    threadId=str(thread), logicalTurnId=value.expectedLogicalTurnId,
                    messageId=value.messageId, requestId=value.requestId, status="accepted",
                ).model_dump(mode="json"))
            await service.steer_root(agent, turn, UUID(value.messageId), value.text)
        receipt = SteerReceipt(
            threadId=str(thread), logicalTurnId=value.expectedLogicalTurnId,
            messageId=value.messageId, status="accepted",
        )
        return JSONResponse(receipt.model_dump(mode="json"))
    except SteerError as error:
        return JSONResponse({"error": {"category": error.category}}, 409)
    except (ValueError, PluginRuntimeError):
        return JSONResponse({"error": {"category": "invalidRequest"}}, 422)


async def _user_input_reply_body(thread, logical_run, value):
    import os
    from src.agent.approvals.state_client import ApprovalStateClient, ApprovalStateError
    from src.agent.tools.user_input_contract import (
        USER_INPUT_UI, UserInputPromptV1, UserInputResponseV1, resolve_history,
    )
    from src.agent.workspace.environment import load_permission_profile_control_environment

    try:
        client = ApprovalStateClient(load_permission_profile_control_environment(os.environ))
        state = await client._get_state(thread)
        if not isinstance(state, dict) or any(task.get("interrupts") for task in state.get("tasks", [])):
            raise SteerError("steerUnavailable")
        record = next((item for item in (state.get("values") or {}).get("ui", [])
                       if item.get("name") == USER_INPUT_UI and item.get("id") == value.requestId), None)
        if record is None:
            raise SteerError("questionStale")
        prompt = UserInputPromptV1.model_validate(record.get("props"))
        if prompt.mode != "async" or prompt.threadId != thread or prompt.logicalRunId != logical_run:
            raise SteerError("questionStale")
        reply = UserInputResponseV1.model_validate(value.model_dump(exclude={"kind", "expectedLogicalTurnId"}))
        history = resolve_history(prompt, reply).model_dump(mode="json")
    except ApprovalStateError as error:
        raise SteerError("steerUnavailable") from error
    return json.dumps({"messageId": value.messageId, "history": history}, ensure_ascii=False, sort_keys=True)


routes = [
    Route("/threads/{thread_id}/execution/{logical_turn_id}/pause", root_pause, methods=["GET", "POST"]),
    Route("/threads/{thread_id}/execution/steer", steer, methods=["POST"]),
    Route("/threads/{thread_id}/execution/end", end_task, methods=["POST"]),
    Route("/threads/{thread_id}/execution/end", end_task_state, methods=["GET"]),
]
