"""WebSocket 执行控制器（基于会话运行态）。"""

from __future__ import annotations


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
