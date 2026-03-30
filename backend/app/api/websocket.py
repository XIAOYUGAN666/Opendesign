"""WebSocket 执行控制器与 chat v1 事件订阅入口。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.runtime.event_stream import EVENT_STREAM
from app.security.api_key_auth import AuthContext, require_api_key
from app.state.run_state_store import RUN_STATE_STORE


class ExecutionController:
    """管理会话中止请求，供运行时轮询。"""

    def __init__(self) -> None:
        self._abort_sessions: set[str] = set()

    def request_abort(self, session_id: str) -> None:
        self._abort_sessions.add(session_id)

    def consume_abort(self, session_id: str) -> bool:
        if session_id not in self._abort_sessions:
            return False
        self._abort_sessions.remove(session_id)
        return True

    def is_abort_requested(self, session_id: str) -> bool:
        return session_id in self._abort_sessions


execution_controller = ExecutionController()

router = APIRouter(prefix="/ws/v1/chat", tags=["chat-ws"])


async def _resolve_ws_auth(
    *,
    websocket: WebSocket,
    token: str | None,
    tenant_id: str | None,
    client_id: str | None,
    user_id: str | None,
) -> AuthContext | None:
    auth_header = websocket.headers.get("authorization")
    if auth_header and auth_header.startswith("Bearer "):
        pass
    elif token:
        auth_header = f"Bearer {token}"
    else:
        return None

    x_tenant_id = websocket.headers.get("x-tenant-id") or tenant_id
    x_client_id = websocket.headers.get("x-client-id") or client_id
    x_user_id = websocket.headers.get("x-user-id") or user_id
    return await require_api_key(
        authorization=auth_header,
        x_tenant_id=x_tenant_id,
        x_client_id=x_client_id,
        x_user_id=x_user_id,
    )


def _is_terminal_event_type(event_type: str) -> bool:
    return event_type in {"final.answer", "task.failed", "error", "cancel_ack"}


@router.websocket("/threads/{thread_id}")
async def ws_chat_thread_events(
    websocket: WebSocket,
    thread_id: str,
    token: str | None = Query(default=None),
    tenant_id: str | None = Query(default=None),
    client_id: str | None = Query(default=None),
    user_id: str | None = Query(default=None),
    run_id: str | None = Query(default=None),
    last_event_seq: int = Query(default=0),
) -> None:
    role = (websocket.headers.get("x-role") or "user").strip().lower()
    if role != "user":
        await websocket.close(code=4403)
        return

    auth = await _resolve_ws_auth(
        websocket=websocket,
        token=token,
        tenant_id=tenant_id,
        client_id=client_id,
        user_id=user_id,
    )
    if auth is None:
        await websocket.close(code=4401)
        return

    thread = await RUN_STATE_STORE.get_thread(thread_id=thread_id)
    if thread is None:
        await websocket.close(code=4404)
        return
    if thread.owner_user_id != auth.user_id:
        await websocket.close(code=4403)
        return

    active_run_id = run_id
    if not active_run_id:
        active_run_id = EVENT_STREAM.latest_run_id_for_thread(thread_id=thread_id)
    if not active_run_id:
        runs = await RUN_STATE_STORE.list_runs(thread_id=thread_id)
        if runs:
            runs.sort(key=lambda item: item.updated_at)
            active_run_id = runs[-1].run_id
    if not active_run_id:
        await websocket.close(code=4404)
        return

    await websocket.accept()

    sent_seq = max(0, last_event_seq)
    replay = EVENT_STREAM.load_since(thread_id=thread_id, run_id=active_run_id, last_event_seq=sent_seq)
    run = await RUN_STATE_STORE.get_run(run_id=active_run_id)
    await websocket.send_json(
        {
            "event_seq": sent_seq,
            "event_type": "resume_ack",
            "thread_id": thread_id,
            "run_id": active_run_id,
            "trace_id": run.trace_id if run is not None else "",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": {
                "last_event_seq": sent_seq,
                "replay_count": len(replay),
            },
        }
    )

    terminal_sent = False
    for event in replay:
        event_type = str(event.get("event_type", ""))
        await websocket.send_json(event)
        event_seq = int(event.get("event_seq", sent_seq))
        sent_seq = max(sent_seq, event_seq)
        if _is_terminal_event_type(event_type):
            terminal_sent = True

    if terminal_sent:
        return

    try:
        while True:
            fresh = EVENT_STREAM.load_since(thread_id=thread_id, run_id=active_run_id, last_event_seq=sent_seq)
            for event in fresh:
                event_type = str(event.get("event_type", ""))
                await websocket.send_json(event)
                event_seq = int(event.get("event_seq", sent_seq))
                sent_seq = max(sent_seq, event_seq)
                if _is_terminal_event_type(event_type):
                    return

            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=0.25)
            except TimeoutError:
                continue
    except WebSocketDisconnect:
        return
