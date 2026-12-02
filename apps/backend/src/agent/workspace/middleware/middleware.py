from __future__ import annotations

from typing import Any

from langchain.agents.middleware import AgentMiddleware

from src.agent.execution.backend import NativeWorkspaceScope
from src.agent.runtime.run_context import EffectiveRunContext


class WorkspaceSessionMiddleware(AgentMiddleware):
    """Checkpoint a logical run's authority and release its native session at completion."""

    def __init__(self, session: NativeWorkspaceScope, effective_run_context: EffectiveRunContext | None) -> None:
        self._session = session
        self.effective_run_context = effective_run_context

    async def abefore_agent(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        if self.effective_run_context is None:
            return None
        return {"effective_run_context": self.effective_run_context.storage_value()}

    async def aafter_agent(self, state: Any, runtime: Any) -> None:
        if self.effective_run_context is not None:
            await self._session.finish()
