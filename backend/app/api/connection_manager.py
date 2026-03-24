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


# 全局单例，由 main.py 导入后在所有路由中共享
manager = ConnectionManager()
