from __future__ import annotations

from typing import Any

from langchain.agents.middleware import AgentMiddleware


class ProjectSessionMiddleware(AgentMiddleware):
    """Bridge the graph's terminal hook to an already exact Project session."""

    def __init__(self, session: Any) -> None:
        self._session = session
        self._finished = False

    async def abefore_agent(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        del state, runtime
        return None

    async def aafter_agent(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        del state, runtime
        if not self._finished:
            await self._session.finish()
            self._finished = True
        return None
