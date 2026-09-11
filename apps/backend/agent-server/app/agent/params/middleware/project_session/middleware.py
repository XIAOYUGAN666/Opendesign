from __future__ import annotations

from typing import Any

from langchain.agents.middleware import AgentMiddleware


class ProjectSessionMiddleware(AgentMiddleware):
    """Bridge the graph's terminal hook to an already exact Project session."""

    def __init__(self, session: Any, effective_run_context: object | None = None) -> None:
        self._session = session
        self.effective_run_context = effective_run_context
        self._finished = False

    async def abefore_agent(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        del state, runtime
        if self.effective_run_context is None:
            return None
        storage_value = getattr(self.effective_run_context, "storage_value", None)
        if not callable(storage_value):
            return None
        return {"effective_run_context": storage_value()}

    async def aafter_agent(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        del state, runtime
        if not self._finished:
            await self._session.finish()
            self._finished = True
        return None
