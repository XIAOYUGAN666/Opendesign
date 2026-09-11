from __future__ import annotations

import pytest

from app.agent.params.middleware.project_session import ProjectSessionMiddleware


class FakeSession:
    def __init__(self) -> None:
        self.finish_calls = 0

    async def finish(self) -> None:
        self.finish_calls += 1


@pytest.mark.asyncio
async def test_project_session_middleware_finishes_once_at_the_terminal_agent_hook() -> None:
    session = FakeSession()
    middleware = ProjectSessionMiddleware(session)

    assert await middleware.abefore_agent({}, object()) is None
    assert await middleware.aafter_agent({}, object()) is None
    assert await middleware.aafter_agent({}, object()) is None
    assert session.finish_calls == 1
