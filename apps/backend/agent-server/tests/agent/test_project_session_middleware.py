from __future__ import annotations

import pytest

from app.agent.params.middleware.project_session import ProjectSessionMiddleware


class FakeSession:
    def __init__(self) -> None:
        self.finish_calls = 0

    async def finish(self) -> None:
        self.finish_calls += 1


class FakeSessionWithParams:
    def __init__(self) -> None:
        self.finish_calls: list[dict[str, bool]] = []

    async def finish(self, *, has_mutations: bool = True, keep_alive: bool = False) -> None:
        self.finish_calls.append({"has_mutations": has_mutations, "keep_alive": keep_alive})


@pytest.mark.asyncio
async def test_project_session_middleware_finishes_once_at_the_terminal_agent_hook() -> None:
    session = FakeSession()
    middleware = ProjectSessionMiddleware(session)

    assert await middleware.abefore_agent({}, object()) is None
    assert await middleware.aafter_agent({}, object()) is None
    assert await middleware.aafter_agent({}, object()) is None
    assert session.finish_calls == 1


@pytest.mark.asyncio
async def test_project_session_middleware_pure_dialogue_triggers_fast_path() -> None:
    session = FakeSessionWithParams()
    middleware = ProjectSessionMiddleware(session)

    # Pure dialogue without any tool calls
    assert await middleware.abefore_agent({}, object()) is None
    assert await middleware.aafter_agent({}, object()) is None

    assert session.finish_calls == [{"has_mutations": False, "keep_alive": True}]


@pytest.mark.asyncio
async def test_project_session_middleware_readonly_tools_trigger_fast_path() -> None:
    session = FakeSessionWithParams()
    middleware = ProjectSessionMiddleware(session)

    class FakeRequest:
        def __init__(self, name: str) -> None:
            self.tool_call = {"name": name}

    async def fake_handler(req: object) -> str:
        return "ok"

    await middleware.awrap_tool_call(FakeRequest("read_file"), fake_handler)
    await middleware.awrap_tool_call(FakeRequest("list_dir"), fake_handler)

    assert await middleware.aafter_agent({}, object()) is None
    assert session.finish_calls == [{"has_mutations": False, "keep_alive": True}]


@pytest.mark.asyncio
async def test_project_session_middleware_write_tools_mark_mutations() -> None:
    session = FakeSessionWithParams()
    middleware = ProjectSessionMiddleware(session)

    class FakeRequest:
        def __init__(self, name: str) -> None:
            self.tool_call = {"name": name}

    async def fake_handler(req: object) -> str:
        return "ok"

    await middleware.awrap_tool_call(FakeRequest("write_file"), fake_handler)

    assert await middleware.aafter_agent({}, object()) is None
    assert session.finish_calls == [{"has_mutations": True, "keep_alive": True}]


@pytest.mark.asyncio
async def test_project_session_middleware_marks_file_tool_and_model_output() -> None:
    class RecordingTiming:
        def __init__(self) -> None:
            self.phases: list[str] = []
            self.log_calls = 0

        def mark(self, phase: str) -> None:
            self.phases.append(phase)

        def log_summary(self) -> None:
            self.log_calls += 1

    session = FakeSessionWithParams()
    session.timing = RecordingTiming()
    middleware = ProjectSessionMiddleware(session)

    class FakeRequest:
        tool_call = {"name": "read_file"}

    async def fake_handler(req: object) -> str:
        return "ok"

    await middleware.awrap_tool_call(FakeRequest(), fake_handler)
    await middleware.aafter_model({}, object())
    await middleware.aafter_agent({}, object())

    assert session.timing.phases == ["first_file_tool", "last_model_output"]
    assert session.timing.log_calls == 1
