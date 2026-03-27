"""
对话相关的 HTTP 与 WebSocket 路由

路由概览：
  GET  /api/sessions          - 查询所有历史会话列表
  POST /api/sessions          - 创建一个新的对话会话
  GET  /api/sessions/{id}/messages - 查询指定会话的消息历史
  WS   /ws/chat/{session_id}  - AI 推理的实时双工通道
"""
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.db import get_db
from app.models.chat import ChatSession, Message
from app.api.connection_manager import manager
from app.api.websocket import execution_controller

router = APIRouter()


# ─────────── HTTP 接口 ───────────

@router.get("/sessions")
async def list_sessions(db: AsyncSession = Depends(get_db)):
    """返回所有会话（按时间倒序）"""
    result = await db.execute(
        select(ChatSession).order_by(ChatSession.updated_at.desc())
    )
    sessions = result.scalars().all()
    return [
        {"id": s.id, "title": s.title, "updated_at": s.updated_at.isoformat()}
        for s in sessions
    ]


@router.post("/sessions")
async def create_session(db: AsyncSession = Depends(get_db)):
    """创建一个新的对话会话"""
    session = ChatSession()
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return {"id": session.id, "title": session.title}


@router.get("/sessions/{session_id}/messages")
async def get_messages(session_id: str, db: AsyncSession = Depends(get_db)):
    """查询指定会话的完整消息历史"""
    result = await db.execute(
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.created_at.asc())
    )
    messages = result.scalars().all()
    return [
        {"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at.isoformat()}
        for m in messages
    ]


# ─────────── WebSocket 接口 ───────────

@router.websocket("/ws/chat/{session_id}")
async def websocket_chat(session_id: str, websocket: WebSocket, db: AsyncSession = Depends(get_db)):
    """
    AI 推理双工通道
    - 接受前端发送的 JSON 消息 {"content": "用户输入"}
    - 将用户消息持久化到数据库
    - （占位）后续将调用 LangGraph Agent 进行推理并流式响应
    """
    await manager.connect(session_id, websocket)
    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)

            if data.get("type") == "abort":
                execution_controller.request_abort(session_id)
                await manager.send_json(
                    session_id,
                    {
                        "type": "step",
                        "step": "已收到中止请求，当前任务将立即停止",
                    },
                )
                await manager.send_json(
                    session_id,
                    {
                        "role": "assistant",
                        "content": "任务已中止，可继续输入新指令。",
                    },
                )
                continue

            user_content = data.get("content", "")

            if execution_controller.consume_abort(session_id):
                await manager.send_json(
                    session_id,
                    {
                        "role": "assistant",
                        "content": "已中止上一轮任务，请重新下发需求。",
                    },
                )
                continue

            # 持久化用户消息
            user_msg = Message(session_id=session_id, role="user", content=user_content)
            db.add(user_msg)
            await db.commit()

            # 占位回复（T008 阶段基础路由验证用，后续将替换为 LangGraph 流式输出）
            placeholder = f"[系统占位] 已收到: {user_content}"
            assistant_msg = Message(session_id=session_id, role="assistant", content=placeholder)
            db.add(assistant_msg)
            await db.commit()

            await manager.send_json(session_id, {"role": "assistant", "content": placeholder})

    except WebSocketDisconnect:
        manager.disconnect(session_id)
