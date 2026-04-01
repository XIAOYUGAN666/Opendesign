from __future__ import annotations

import asyncio
import logging
import os
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from app.api.connection_manager import manager
from app.core.errors import INVALID_REQUEST, RETRY_IN_PROGRESS, TASK_NOT_FOUND, TASK_NOT_RETRYABLE, raise_http_error
from app.models.assistant_runtime import ASSISTANT_RUNTIME_STORE
from app.runtime.config_service import ASSISTANT_CONFIG_SERVICE
from app.models.agent import ExecuteRequestModel, ExecuteResponseModel, StatusResponseModel, TaskStatus
from app.runtime.event_mapper import build_heartbeat_event, build_resume_ack_event, map_status_for_api
from app.runtime.config import SETTINGS
from app.runtime.orchestrator import AgentExecutionRequest, ORCHESTRATOR
from app.runtime.queue_scheduler import QUEUE_SCHEDULER
from app.runtime.retry_policy import is_retryable
from app.security.api_key_auth import AuthContext, require_api_key
from app.security.session_access import assert_session_access
from app.security.scope_guard import assert_task_access, require_scope
from app.state.store import RUN_STATE_STORE
from app.state.task_repository import TASK_REPOSITORY
from app.telemetry.events import build_event
from app.telemetry.metrics import METRICS

router = APIRouter(prefix="/agent", tags=["agent"])
LOGGER = logging.getLogger(__name__)


class ConfigVersionRequest(BaseModel):
    model_profile: str = Field(min_length=1)
    prompt_template: str = Field(min_length=1)
    tool_profile: str = Field(min_length=1)
    note: str = Field(default="")


def _compact_text(value: str, limit: int = 40) -> str:
    cleaned = " ".join(value.split())
    if len(cleaned) <= limit:
        return cleaned
    return f"{cleaned[: limit - 1]}…"


def _to_config_response(record) -> dict:
    return {
        "version_id": record.version_id,
        "tenant_id": record.tenant_id,
        "model_profile": record.model_profile,
        "prompt_template": record.prompt_template,
        "tool_profile": record.tool_profile,
        "note": record.note,
        "active": record.active,
        "created_by": record.created_by,
        "created_at": record.created_at,
    }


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
            output = event.get("output")
            if isinstance(output, str) and output.strip():
                await ASSISTANT_RUNTIME_STORE.append_message(
                    message_id=f"msg_{uuid.uuid4().hex[:16]}",
                    session_id=request.session_id,
                    role="assistant",
                    content=output,
                    stream_state="completed",
                    metadata={"task_id": request.task_id},
                )
        elif event.get("type") == "error":
            final_status = "failed"
            error_message = event.get("message")
            await ASSISTANT_RUNTIME_STORE.append_message(
                message_id=f"msg_{uuid.uuid4().hex[:16]}",
                session_id=request.session_id,
                role="assistant",
                content=str(error_message or "任务失败"),
                stream_state="failed",
                metadata={"task_id": request.task_id, "code": event.get("code")},
            )
        elif event.get("type") == "cancel_ack":
            final_status = "cancelled"
            await ASSISTANT_RUNTIME_STORE.append_message(
                message_id=f"msg_{uuid.uuid4().hex[:16]}",
                session_id=request.session_id,
                role="assistant",
                content="任务已取消",
                stream_state="cancelled",
                metadata={"task_id": request.task_id},
            )

    if request.is_retry:
        await TASK_REPOSITORY.finish_retry(request.task_id, status=final_status)


def _emit_access_denied_audit(*, task_id: str, session_id: str, ctx: AuthContext, reason: str) -> None:
    METRICS.incr("session_access_denied_total")
    event = build_event(
        event_type="session_access_denied",
        run_id="access_audit",
        trace_id="access_audit",
        task_id=task_id,
        session_id=session_id,
        tenant_id=ctx.tenant_id,
        user_id=ctx.user_id,
        payload={"reason": reason, "client_id": ctx.client_id},
    )
    LOGGER.warning("session_access_denied %s", event)


def _merge_replay_events(*, in_memory_events: list[dict], persisted_events: list[dict], last_event_seq: int) -> list[dict]:
    """Merge replay windows from two sources and drop duplicated seq events."""
    by_seq: dict[int, dict] = {}
    passthrough: list[dict] = []

    for event in [*in_memory_events, *persisted_events]:
        seq = event.get("seq")
        if isinstance(seq, int):
            if seq <= last_event_seq:
                continue
            if seq in by_seq:
                continue
            by_seq[seq] = event
            continue
        passthrough.append(event)

    ordered = [by_seq[seq] for seq in sorted(by_seq)]
    return ordered + passthrough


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
    session_id = ""
    if isinstance(payload.context, dict):
        session_id = str(payload.context.get("session_id", "")).strip()
    if not session_id:
        session_id = f"session_{uuid.uuid4().hex[:12]}"

    model = payload.model_profile.strip() if payload.model_profile else resolve_default_model()
    queue_position = QUEUE_SCHEDULER.estimate_queue_position(session_id)

    await TASK_REPOSITORY.create_task(
        task_id=task_id,
        tenant_id=ctx.tenant_id,
        client_id=ctx.client_id,
        user_id=ctx.user_id,
        session_id=session_id,
        input_prompt=payload.input_prompt,
        status="queued",
        trace_id=trace_id,
        run_id=run_id,
    )

    await ASSISTANT_RUNTIME_STORE.ensure_session(
        session_id=session_id,
        tenant_id=ctx.tenant_id,
        owner_user_id=ctx.user_id,
    )
    await ASSISTANT_RUNTIME_STORE.set_last_task(session_id=session_id, task_id=task_id)
    await ASSISTANT_RUNTIME_STORE.append_message(
        message_id=f"msg_{uuid.uuid4().hex[:16]}",
        session_id=session_id,
        role="user",
        content=payload.input_prompt,
        stream_state="completed",
        metadata={"task_id": task_id},
    )

    request = AgentExecutionRequest(
        task_id=task_id,
        tenant_id=ctx.tenant_id,
        client_id=ctx.client_id,
        user_id=ctx.user_id,
        session_id=session_id,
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
        status=TaskStatus.queued,
        trace_id=trace_id,
        run_id=run_id,
        queue_position=queue_position,
    )


@router.get("/{task_id}/status", response_model=StatusResponseModel)
async def get_task_status(
    task_id: str,
    x_admin_grant_until: str | None = Header(default=None),
    ctx: AuthContext = Depends(require_api_key),
) -> StatusResponseModel:
    require_scope(ctx, "agent:read")
    task = await TASK_REPOSITORY.get_task(task_id)
    if not task:
        raise_http_error(TASK_NOT_FOUND)

    assert_task_access(ctx=ctx, tenant_id=task.tenant_id, client_id=task.client_id)
    try:
        assert_session_access(ctx=ctx, owner_user_id=task.user_id, admin_grant_until=x_admin_grant_until)
    except HTTPException as exc:
        _emit_access_denied_audit(
            task_id=task.task_id,
            session_id=task.session_id,
            ctx=ctx,
            reason=str(exc.detail),
        )
        raise

    can_retry, _ = is_retryable(status=task.status, retry_count=task.retry_count, max_retries=task.max_retries)
    error_code = None
    if isinstance(task.error, dict):
        code = task.error.get("code")
        if isinstance(code, str):
            error_code = code

    return StatusResponseModel(
        task_id=task.task_id,
        status=TaskStatus(map_status_for_api(task.status)),
        current_step_index=task.current_step_index,
        retry_count=task.retry_count,
        last_updated=task.last_updated,
        summary=f"session={task.session_id}",
        error_code=error_code,
        can_retry=can_retry,
        error=task.error,
    )


@router.post("/{task_id}/retry", response_model=StatusResponseModel)
async def retry_task(
    task_id: str,
    x_admin_grant_until: str | None = Header(default=None),
    ctx: AuthContext = Depends(require_api_key),
) -> StatusResponseModel:
    require_scope(ctx, "agent:retry")
    METRICS.incr("retry_requested_total")
    task = await TASK_REPOSITORY.get_task(task_id)
    if not task:
        raise_http_error(TASK_NOT_FOUND)

    assert_task_access(ctx=ctx, tenant_id=task.tenant_id, client_id=task.client_id)
    try:
        assert_session_access(ctx=ctx, owner_user_id=task.user_id, admin_grant_until=x_admin_grant_until)
    except HTTPException as exc:
        _emit_access_denied_audit(
            task_id=task.task_id,
            session_id=task.session_id,
            ctx=ctx,
            reason=str(exc.detail),
        )
        raise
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
        user_id=task.user_id,
        session_id=task.session_id,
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

    latest = await TASK_REPOSITORY.get_task(task_id) or task
    can_retry, _ = is_retryable(status=latest.status, retry_count=latest.retry_count, max_retries=latest.max_retries)
    error_code = None
    if isinstance(latest.error, dict):
        code = latest.error.get("code")
        if isinstance(code, str):
            error_code = code
    if latest.status == "completed":
        METRICS.incr("retry_success_total")
    elif latest.status == "failed":
        METRICS.incr("retry_failed_total")

    return StatusResponseModel(
        task_id=latest.task_id,
        status=TaskStatus(map_status_for_api(latest.status)),
        current_step_index=latest.current_step_index,
        retry_count=latest.retry_count,
        last_updated=latest.last_updated,
        summary=f"session={latest.session_id}",
        error_code=error_code,
        can_retry=can_retry,
        error=latest.error,
    )


@router.post("/{task_id}/cancel", response_model=StatusResponseModel)
async def cancel_task(
    task_id: str,
    x_admin_grant_until: str | None = Header(default=None),
    ctx: AuthContext = Depends(require_api_key),
) -> StatusResponseModel:
    require_scope(ctx, "agent:execute")
    task = await TASK_REPOSITORY.get_task(task_id)
    if not task:
        raise_http_error(TASK_NOT_FOUND)

    assert_task_access(ctx=ctx, tenant_id=task.tenant_id, client_id=task.client_id)
    try:
        assert_session_access(ctx=ctx, owner_user_id=task.user_id, admin_grant_until=x_admin_grant_until)
    except HTTPException as exc:
        _emit_access_denied_audit(
            task_id=task.task_id,
            session_id=task.session_id,
            ctx=ctx,
            reason=str(exc.detail),
        )
        raise

    if not SETTINGS.allow_cancel_current:
        raise_http_error(INVALID_REQUEST, message="当前环境未启用取消能力")

    QUEUE_SCHEDULER.request_cancel_task(task_id)
    QUEUE_SCHEDULER.request_cancel_current(task.session_id)
    METRICS.incr("cancel_requested_total")

    latest = await TASK_REPOSITORY.get_task(task_id) or task
    can_retry, _ = is_retryable(status=latest.status, retry_count=latest.retry_count, max_retries=latest.max_retries)
    error_code = None
    if isinstance(latest.error, dict):
        code = latest.error.get("code")
        if isinstance(code, str):
            error_code = code

    return StatusResponseModel(
        task_id=latest.task_id,
        status=TaskStatus(map_status_for_api(latest.status)),
        current_step_index=latest.current_step_index,
        retry_count=latest.retry_count,
        last_updated=latest.last_updated,
        summary=f"session={latest.session_id}",
        error_code=error_code,
        can_retry=can_retry,
        error=latest.error,
    )


@router.get("/sessions/{session_id}/history")
async def get_session_history(
    session_id: str,
    x_admin_grant_until: str | None = Header(default=None),
    ctx: AuthContext = Depends(require_api_key),
) -> dict:
    require_scope(ctx, "agent:read")
    session = await ASSISTANT_RUNTIME_STORE.get_session(session_id=session_id)
    if not session:
        raise_http_error(TASK_NOT_FOUND, message="会话不存在")

    if session.tenant_id != ctx.tenant_id:
        raise_http_error(TASK_NOT_FOUND, message="会话不存在")

    try:
        assert_session_access(ctx=ctx, owner_user_id=session.owner_user_id, admin_grant_until=x_admin_grant_until)
    except HTTPException as exc:
        _emit_access_denied_audit(
            task_id=session.last_task_id or "session_history",
            session_id=session_id,
            ctx=ctx,
            reason=str(exc.detail),
        )
        raise

    messages = await ASSISTANT_RUNTIME_STORE.list_messages(session_id=session_id)
    return {
        "session_id": session.session_id,
        "owner_user_id": session.owner_user_id,
        "last_task_id": session.last_task_id,
        "messages": messages,
    }


@router.get("/sessions")
async def list_sessions(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: AuthContext = Depends(require_api_key),
) -> dict:
    require_scope(ctx, "agent:read")
    all_sessions = await ASSISTANT_RUNTIME_STORE.list_sessions(limit=max(limit, 200))

    visible = [
        item
        for item in all_sessions
        if item.tenant_id == ctx.tenant_id and item.owner_user_id == ctx.user_id
    ]
    visible.sort(key=lambda item: item.updated_at, reverse=True)

    summaries: list[dict] = []
    for session in visible[:limit]:
        messages = await ASSISTANT_RUNTIME_STORE.list_messages(session_id=session.session_id)

        first_user = next(
            (
                str(message.get("content", "")).strip()
                for message in messages
                if str(message.get("role", "")) == "user" and str(message.get("content", "")).strip()
            ),
            "",
        )
        title = _compact_text(first_user, 32) if first_user else "新对话"
        last_message = _compact_text(str(messages[-1].get("content", "")), 80) if messages else ""

        summaries.append(
            {
                "session_id": session.session_id,
                "title": title,
                "last_message": last_message,
                "message_count": len(messages),
                "last_task_id": session.last_task_id,
                "created_at": session.created_at,
                "updated_at": session.updated_at,
            }
        )

    return {"sessions": summaries}


@router.post("/sessions")
async def create_session(
    ctx: AuthContext = Depends(require_api_key),
) -> dict:
    require_scope(ctx, "agent:execute")
    session_id = f"session_{uuid.uuid4().hex[:12]}"
    await ASSISTANT_RUNTIME_STORE.ensure_session(
        session_id=session_id,
        tenant_id=ctx.tenant_id,
        owner_user_id=ctx.user_id,
    )
    await ASSISTANT_RUNTIME_STORE.append_retention_audit(
        session_id=session_id,
        tenant_id=ctx.tenant_id,
        action="session_created",
        details={"source": "api"},
    )
    now = datetime.now(timezone.utc).isoformat()
    return {
        "session_id": session_id,
        "title": "新对话",
        "last_message": "",
        "message_count": 0,
        "last_task_id": None,
        "created_at": now,
        "updated_at": now,
    }


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(
    session_id: str,
    x_admin_grant_until: str | None = Header(default=None),
    ctx: AuthContext = Depends(require_api_key),
) -> Response:
    require_scope(ctx, "agent:read")
    session = await ASSISTANT_RUNTIME_STORE.get_session(session_id=session_id)
    if not session:
        raise_http_error(TASK_NOT_FOUND, message="会话不存在")
    if session.tenant_id != ctx.tenant_id:
        raise_http_error(TASK_NOT_FOUND, message="会话不存在")

    try:
        assert_session_access(ctx=ctx, owner_user_id=session.owner_user_id, admin_grant_until=x_admin_grant_until)
    except HTTPException as exc:
        _emit_access_denied_audit(
            task_id=session.last_task_id or "session_delete",
            session_id=session_id,
            ctx=ctx,
            reason=str(exc.detail),
        )
        raise

    await ASSISTANT_RUNTIME_STORE.delete_session(session_id=session_id)
    await ASSISTANT_RUNTIME_STORE.append_retention_audit(
        session_id=session_id,
        tenant_id=ctx.tenant_id,
        action="session_deleted",
        details={"actor_user_id": ctx.user_id},
    )
    return Response(status_code=204)


@router.post("/config/versions")
async def create_config_version(
    payload: ConfigVersionRequest,
    ctx: AuthContext = Depends(require_api_key),
) -> dict:
    require_scope(ctx, "agent:admin")
    created = await ASSISTANT_CONFIG_SERVICE.apply(
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        model_profile=payload.model_profile,
        prompt_template=payload.prompt_template,
        tool_profile=payload.tool_profile,
        note=payload.note,
    )
    return _to_config_response(created)


@router.get("/config/active")
async def get_active_config(
    ctx: AuthContext = Depends(require_api_key),
) -> dict:
    require_scope(ctx, "agent:admin")
    active = await ASSISTANT_CONFIG_SERVICE.get_active(tenant_id=ctx.tenant_id)
    if not active:
        raise_http_error(TASK_NOT_FOUND, message="当前租户尚无有效配置")
    return _to_config_response(active)


@router.post("/config/{version_id}/rollback")
async def rollback_config_version(
    version_id: str,
    ctx: AuthContext = Depends(require_api_key),
) -> dict:
    require_scope(ctx, "agent:admin")
    rolled = await ASSISTANT_CONFIG_SERVICE.rollback(
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        version_id=version_id,
    )
    if not rolled:
        raise_http_error(TASK_NOT_FOUND, message="配置版本不存在")
    return _to_config_response(rolled)


@router.get("/config/audit")
async def get_config_audit(
    limit: int = Query(default=50, ge=1, le=200),
    ctx: AuthContext = Depends(require_api_key),
) -> dict:
    require_scope(ctx, "agent:admin")
    events = await ASSISTANT_CONFIG_SERVICE.audit(tenant_id=ctx.tenant_id, limit=limit)
    return {"events": events}


@router.websocket("/ws/agent/{task_id}")
async def ws_task_events(
    websocket: WebSocket,
    task_id: str,
    token: str | None = Query(default=None),
    tenant_id: str | None = Query(default=None),
    client_id: str | None = Query(default=None),
    user_id: str | None = Query(default=None),
    last_event_seq: int = Query(default=0),
    x_tenant_id: str | None = Header(default=None),
    x_client_id: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
    x_admin_grant_until: str | None = Header(default=None),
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
            x_tenant_id=x_tenant_id or tenant_id,
            x_client_id=x_client_id or client_id,
            x_user_id=x_user_id or user_id,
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
        assert_session_access(ctx=ctx, owner_user_id=task.user_id, admin_grant_until=x_admin_grant_until)
    except HTTPException as exc:
        _emit_access_denied_audit(
            task_id=task.task_id,
            session_id=task.session_id,
            ctx=ctx,
            reason=str(exc.detail),
        )
        await websocket.close(code=4403)
        return

    await manager.connect_task(task_id, websocket)

    # 先发送内存窗口内缓存，再补发持久化窗口。
    replay_in_memory = manager.events_since(task_id, last_event_seq)
    persisted = await RUN_STATE_STORE.load_events_since(thread_id=task_id, last_seq=last_event_seq)
    replay = _merge_replay_events(
        in_memory_events=replay_in_memory,
        persisted_events=persisted,
        last_event_seq=last_event_seq,
    )

    for event in replay:
        await websocket.send_json(event)

    if last_event_seq > 0:
        try:
            updated = datetime.fromisoformat(task.last_updated)
            if updated.tzinfo is None:
                updated = updated.replace(tzinfo=timezone.utc)
            duration_ms = int((datetime.now(timezone.utc) - updated.astimezone(timezone.utc)).total_seconds() * 1000)
            if duration_ms >= 0:
                METRICS.incr("recovery_events_total")
                METRICS.add("recovery_duration_ms_total", duration_ms)
        except ValueError:
            pass

    await websocket.send_json(
        build_resume_ack_event(
            task_id=task_id,
            from_seq=last_event_seq,
            to_seq=replay[-1]["seq"] if replay else last_event_seq,
        )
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
                await websocket.send_json(build_heartbeat_event(task_id=task_id, seq=latest_seq))
    except WebSocketDisconnect:
        manager.disconnect_task(task_id, websocket)
