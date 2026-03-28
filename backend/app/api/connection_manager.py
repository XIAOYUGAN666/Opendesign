"""
全局 WebSocket 连接管理器 (ConnectionManager)

功能：
- 维护所有活跃 WebSocket 连接的生命周期
- 支持向单个连接发送消息（单播）
- 允许安全地移除已断开的连接，防止资源泄漏
"""
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        # key: session_id, value: WebSocket 实例
        self.active_connections: dict[str, WebSocket] = {}
        # key: task_id, value: list[WebSocket]
        self.task_connections: dict[str, list[WebSocket]] = {}
        # key: task_id, value: list[event]
        self.task_events: dict[str, list[dict]] = {}
        self.max_event_buffer = 200

    async def connect(self, session_id: str, websocket: WebSocket) -> None:
        """完成 WebSocket 握手并注册连接"""
        await websocket.accept()
        self.active_connections[session_id] = websocket

    def disconnect(self, session_id: str) -> None:
        """移除已断开或强制关闭的连接"""
        self.active_connections.pop(session_id, None)

    async def send_text(self, session_id: str, message: str) -> None:
        """向指定 session 的连接推送文本消息（流式 token 或 JSON 事件）"""
        websocket = self.active_connections.get(session_id)
        if websocket:
            await websocket.send_text(message)

    async def send_json(self, session_id: str, data: dict) -> None:
        """向指定 session 的连接推送 JSON 格式事件"""
        websocket = self.active_connections.get(session_id)
        if websocket:
            await websocket.send_json(data)

    async def connect_task(self, task_id: str, websocket: WebSocket) -> None:
        """注册任务事件通道连接。"""
        await websocket.accept()
        self.task_connections.setdefault(task_id, []).append(websocket)

    def disconnect_task(self, task_id: str, websocket: WebSocket) -> None:
        """移除任务事件通道连接。"""
        conns = self.task_connections.get(task_id, [])
        self.task_connections[task_id] = [ws for ws in conns if ws is not websocket]
        if not self.task_connections[task_id]:
            self.task_connections.pop(task_id, None)

    async def send_task_json(self, task_id: str, data: dict) -> None:
        """向订阅同一 task_id 的所有连接广播 JSON 事件。"""
        conns = self.task_connections.get(task_id, [])
        if not conns:
            return

        alive: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(data)
                alive.append(ws)
            except Exception:
                # 连接已断开则不再保留
                continue
        if alive:
            self.task_connections[task_id] = alive
        else:
            self.task_connections.pop(task_id, None)

    def record_task_event(self, task_id: str, event: dict) -> None:
        """记录任务事件，支持断线恢复补发。"""
        buffer = self.task_events.setdefault(task_id, [])
        buffer.append(event)
        if len(buffer) > self.max_event_buffer:
            del buffer[0 : len(buffer) - self.max_event_buffer]

    def events_since(self, task_id: str, last_seq: int) -> list[dict]:
        """返回序号大于 last_seq 的事件。"""
        result: list[dict] = []
        for event in self.task_events.get(task_id, []):
            seq = event.get("seq")
            if isinstance(seq, int) and seq > last_seq:
                result.append(event)
        return result


# 全局单例，由 main.py 导入后在所有路由中共享
manager = ConnectionManager()
