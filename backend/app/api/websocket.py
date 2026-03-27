"""WebSocket 中断控制器。"""

from __future__ import annotations


class ExecutionController:
    """管理会话级中断信号。"""

    def __init__(self) -> None:
        self._abort_sessions: set[str] = set()

    def request_abort(self, session_id: str) -> None:
        self._abort_sessions.add(session_id)

    def consume_abort(self, session_id: str) -> bool:
        if session_id not in self._abort_sessions:
            return False
        self._abort_sessions.remove(session_id)
        return True


execution_controller = ExecutionController()
