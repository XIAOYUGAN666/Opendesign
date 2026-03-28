from __future__ import annotations

import asyncio
import os
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, WebSocket, WebSocketDisconnect

from app.api.connection_manager import manager
from app.core.errors import RETRY_IN_PROGRESS, TASK_NOT_FOUND, TASK_NOT_RETRYABLE, raise_http_error
from app.models.agent import ExecuteRequestModel, ExecuteResponseModel, StatusResponseModel, TaskStatus
from app.runtime.orchestrator import AgentExecutionRequest, ORCHESTRATOR
from app.runtime.retry_policy import is_retryable
from app.security.api_key_auth import AuthContext, require_api_key
from app.security.scope_guard import assert_task_access, require_scope
from app.state.store import RUN_STATE_STORE
from app.state.task_repository import TASK_REPOSITORY

router = APIRouter(prefix="/agent", tags=["agent"])


def resolve_default_model() -> str:
    # Keep backward compatibility while making execute/retry use the same default source.
    return (
        os.getenv("MODEL_PROVIDER_DEFAULT", "").strip()
        or os.getenv("DEFAULT_MODEL", "").strip()
        or "openai:gpt-4.1-mini"
    )


async def _run_task(request: AgentExecutionRequest) -> None:
    final_status = "running"
    async for event in ORCHESTRATOR.stream(request):
        manager.record_task_event(request.task_id, event)
        seq = event.get("seq")
        if isinstance(seq, int):
            await RUN_STATE_STORE.save_event(thread_id=request.task_id, seq=seq, event=event)
        await manager.send_task_json(request.task_id, event)
        if event.get("type") == "result":
            final_status = "completed"
        elif event.get("type") == "error":
            final_status = "failed"

    if request.is_retry:
        await TASK_REPOSITORY.finish_retry(request.task_id, status=final_status)


@router.post("/execute", response_model=ExecuteResponseModel)
async def execute_task(
    payload: ExecuteRequestModel,
    ctx: AuthContext = Depends(require_api_key),
) -> ExecuteResponseModel:
    require_scope(ctx, "agent:execute")
    await TASK_REPOSITORY.ensure_schema()

    task_id = f"task_{uuid.uuid4().hex[:12]}"
    trace_id = uuid.uuid4().hex
    run_id = uuid.uuid4().hex

    model = payload.model_profile.strip() if payload.model_profile else resolve_default_model()

    await TASK_REPOSITORY.create_task(
        task_id=task_id,
        tenant_id=ctx.tenant_id,
        client_id=ctx.client_id,
        input_prompt=payload.input_prompt,
        status="pending",
        trace_id=trace_id,
        run_id=run_id,
    )

    request = AgentExecutionRequest(
        task_id=task_id,
        tenant_id=ctx.tenant_id,
        client_id=ctx.client_id,
        input_prompt=payload.input_prompt,
        model=model,
        trace_id=trace_id,
        run_id=run_id,
    )
    if os.getenv("AGENT_EXECUTE_INLINE", "1").strip() == "1":
        http_timeout = float(os.getenv("AGENT_HTTP_TIMEOUT_SECONDS", "60"))
        await asyncio.wait_for(_run_task(request), timeout=http_timeout)
    else:
        asyncio.create_task(_run_task(request))

    return ExecuteResponseModel(
        task_id=task_id,
        status=TaskStatus.pending,
        trace_id=trace_id,
        run_id=run_id,
    )


@router.get("/{task_id}/status", response_model=StatusResponseModel)
async def get_task_status(task_id: str, ctx: AuthContext = Depends(require_api_key)) -> StatusResponseModel:
    require_scope(ctx, "agent:read")
    task = await TASK_REPOSITORY.get_task(task_id)
    if not task:
        raise_http_error(TASK_NOT_FOUND)

    assert_task_access(ctx=ctx, tenant_id=task.tenant_id, client_id=task.client_id)
    return StatusResponseModel(
        task_id=task.task_id,
        status=TaskStatus(task.status),
        current_step_index=task.current_step_index,
        retry_count=task.retry_count,
        last_updated=task.last_updated,
        error=task.error,
    )


@router.post("/{task_id}/retry", response_model=StatusResponseModel)
async def retry_task(task_id: str, ctx: AuthContext = Depends(require_api_key)) -> StatusResponseModel:
    require_scope(ctx, "agent:retry")
    task = await TASK_REPOSITORY.get_task(task_id)
    if not task:
        raise_http_error(TASK_NOT_FOUND)

    assert_task_access(ctx=ctx, tenant_id=task.tenant_id, client_id=task.client_id)
    if await TASK_REPOSITORY.is_retry_in_progress(task_id):
        raise_http_error(RETRY_IN_PROGRESS)

    ok, reason = is_retryable(status=task.status, retry_count=task.retry_count, max_retries=task.max_retries)
    if not ok:
        raise_http_error(TASK_NOT_RETRYABLE, message=reason)

    accepted = await TASK_REPOSITORY.start_retry(task_id)
    if not accepted:
        raise_http_error(RETRY_IN_PROGRESS)

    # 生产环境所需真实参数由运维通过环境变量提供，避免硬编码模型配置。
    model = resolve_default_model()
    request = AgentExecutionRequest(
        task_id=task.task_id,
        tenant_id=task.tenant_id,
        client_id=task.client_id,
        input_prompt=task.input_prompt,
        model=model,
        trace_id=task.trace_id,
        run_id=task.run_id,
        is_retry=True,
    )
    if os.getenv("AGENT_EXECUTE_INLINE", "1").strip() == "1":
        http_timeout = float(os.getenv("AGENT_HTTP_TIMEOUT_SECONDS", "60"))
        await asyncio.wait_for(_run_task(request), timeout=http_timeout)
    else:
        asyncio.create_task(_run_task(request))

    latest = await TASK_REPOSITORY.get_task(task_id)
    return StatusResponseModel(
        task_id=latest.task_id,
        status=TaskStatus(latest.status),
        current_step_index=latest.current_step_index,
        retry_count=latest.retry_count,
        last_updated=latest.last_updated,
        error=latest.error,
    )


@router.websocket("/ws/agent/{task_id}")
async def ws_task_events(
    websocket: WebSocket,
    task_id: str,
    token: str | None = Query(default=None),
    last_event_seq: int = Query(default=0),
    x_tenant_id: str | None = Header(default=None),
    x_client_id: str | None = Header(default=None),
):
    auth_header = websocket.headers.get("authorization")
    if auth_header and auth_header.startswith("Bearer "):
        pass
    elif token:
        auth_header = f"Bearer {token}"
    else:
        await websocket.close(code=4401)
        return

    try:
        ctx = await require_api_key(
            authorization=auth_header,
            x_tenant_id=x_tenant_id,
            x_client_id=x_client_id,
        )
    except HTTPException:
        await websocket.close(code=4403)
        return

    task = await TASK_REPOSITORY.get_task(task_id)
    if not task:
        await websocket.close(code=4404)
        return

    try:
        assert_task_access(ctx=ctx, tenant_id=task.tenant_id, client_id=task.client_id)
    except HTTPException:
        await websocket.close(code=4403)
        return

    await manager.connect_task(task_id, websocket)

    # 先发送内存窗口内缓存，再补发持久化窗口。
    replay = manager.events_since(task_id, last_event_seq)
    for event in replay:
        await websocket.send_json(event)

    persisted = await RUN_STATE_STORE.load_events_since(thread_id=task_id, last_seq=last_event_seq)
    for event in persisted:
        await websocket.send_json(event)

    await websocket.send_json(
        {
            "type": "resume_ack",
            "task_id": task_id,
            "from_seq": last_event_seq,
            "to_seq": replay[-1]["seq"] if replay else last_event_seq,
        }
    )

    heartbeat_interval = float(os.getenv("AGENT_WS_HEARTBEAT_SECONDS", "15"))
    latest_seq = last_event_seq
    if replay and isinstance(replay[-1].get("seq"), int):
        latest_seq = int(replay[-1]["seq"])

    try:
        while True:
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=heartbeat_interval)
            except TimeoutError:
                latest_seq += 1
                await websocket.send_json(
                    {
                        "type": "heartbeat",
                        "task_id": task_id,
                        "seq": latest_seq,
                        "ts": datetime.now(timezone.utc).isoformat(),
                    }
                )
    except WebSocketDisconnect:
        manager.disconnect_task(task_id, websocket)
