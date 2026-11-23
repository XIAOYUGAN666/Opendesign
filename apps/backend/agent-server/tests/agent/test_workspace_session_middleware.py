from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from app.agent.params.backend import create_backend_param
from app.agent.params.backend.lazy_workspace import WorkspaceRunScope
from app.agent.params.middleware.workspace_session import WorkspaceSessionMiddleware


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


async def test_model_checkpoint_replaces_stale_workspace_authority() -> None:
    current = {"logicalRunId": "current-run"}
    session = SimpleNamespace(effective_run_context=SimpleNamespace(storage_value=lambda: current))
    middleware = WorkspaceSessionMiddleware(session)

    assert await middleware.aafter_model(
        {"effective_run_context": {"logicalRunId": "previous-run"}}, object(),
    ) == {"effective_run_context": current}
    assert await middleware.aafter_model({"effective_run_context": current}, object()) is None


@pytest.mark.asyncio
async def test_workspace_session_middleware_finishes_once_at_the_terminal_agent_hook() -> None:
    session = FakeSession()
    middleware = WorkspaceSessionMiddleware(session)

    assert await middleware.abefore_agent({}, object()) is None
    assert await middleware.aafter_agent({}, object()) is None
    assert await middleware.aafter_agent({}, object()) is None
    assert session.finish_calls == 1


@pytest.mark.asyncio
async def test_workspace_session_middleware_pure_dialogue_triggers_fast_path() -> None:
    session = FakeSessionWithParams()
    middleware = WorkspaceSessionMiddleware(session)

    # Pure dialogue without any tool calls
    assert await middleware.abefore_agent({}, object()) is None
    assert await middleware.aafter_agent({}, object()) is None

    assert session.finish_calls == [{"has_mutations": False, "keep_alive": True}]


@pytest.mark.asyncio
async def test_workspace_session_middleware_readonly_tools_trigger_fast_path() -> None:
    session = FakeSessionWithParams()
    middleware = WorkspaceSessionMiddleware(session)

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
async def test_workspace_session_middleware_write_tools_mark_mutations() -> None:
    session = FakeSessionWithParams()
    middleware = WorkspaceSessionMiddleware(session)

    class FakeRequest:
        def __init__(self, name: str) -> None:
            self.tool_call = {"name": name}

    async def fake_handler(req: object) -> str:
        return "ok"

    await middleware.awrap_tool_call(FakeRequest("write_file"), fake_handler)

    assert await middleware.aafter_agent({}, object()) is None
    assert session.finish_calls == [{"has_mutations": True, "keep_alive": True}]


@pytest.mark.asyncio
async def test_workspace_session_middleware_marks_file_tool_and_model_output() -> None:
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
    middleware = WorkspaceSessionMiddleware(session)

    class FakeRequest:
        tool_call = {"name": "read_file"}

    async def fake_handler(req: object) -> str:
        return "ok"

    await middleware.awrap_tool_call(FakeRequest(), fake_handler)
    await middleware.aafter_model({}, object())
    await middleware.aafter_agent({}, object())

    assert session.timing.phases == ["first_file_tool", "last_model_output"]
    assert session.timing.log_calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("read_file", {"file_path": "/skills/example-skill/SKILL.md"}),
        ("ls", {"path": "/skills/example-skill"}),
        ("grep", {"pattern": "timber", "path": "/memories"}),
        ("glob", {"pattern": "*.md", "path": "/conversation_history"}),
    ],
)
async def test_local_mount_reads_do_not_start_workspace_workspace(name, args) -> None:
    class LocalOnlySession:
        async def ensure_workspace(self) -> None:
            raise AssertionError("local mount must not start E2B")

    class Request:
        tool_call = {"name": name, "args": args}

    async def handler(_request):
        return "local result"

    assert await WorkspaceSessionMiddleware(LocalOnlySession()).awrap_tool_call(
        Request(), handler
    ) == "local result"


@pytest.mark.asyncio
async def test_workspace_read_still_starts_workspace_workspace() -> None:
    class RecordingSession:
        def __init__(self):
            self.starts = 0

        async def ensure_workspace(self):
            self.starts += 1

    class Request:
        tool_call = {"name": "read_file", "args": {"file_path": "/workspace/a.txt"}}

    session = RecordingSession()

    async def handler(_request):
        assert session.starts == 1
        return "workspace result"

    assert await WorkspaceSessionMiddleware(session).awrap_tool_call(
        Request(), handler
    ) == "workspace result"


@pytest.mark.asyncio
async def test_workspace_skill_read_returns_file_without_creating_e2b(tmp_path: Path) -> None:
    async def forbidden_session_factory():
        raise AssertionError("local skill read must not create an execution session")

    scope = WorkspaceRunScope(forbidden_session_factory)
    skill_file = tmp_path / "example-skill" / "SKILL.md"
    skill_file.parent.mkdir()
    skill_file.write_text("# example-skill\n", encoding="utf-8")
    backend = create_backend_param(backend=scope.backend, skills_root=tmp_path)

    class Request:
        tool_call = {
            "name": "read_file",
            "args": {"file_path": "/skills/example-skill/SKILL.md"},
        }

    async def handler(_request):
        return await backend.aread("/skills/example-skill/SKILL.md", 0, 5)

    result = await WorkspaceSessionMiddleware(scope).awrap_tool_call(Request(), handler)
    assert result.file_data is not None
    assert "example-skill" in result.file_data["content"].lower()
    assert scope.started is False

@pytest.mark.asyncio
async def test_workspace_web_tools_do_not_open_e2b():
    from types import SimpleNamespace
    class Session:
        ensures = 0
        async def ensure_workspace(self):
            self.ensures += 1
        async def finish(self, **kwargs):
            self.finished = kwargs
    session = Session()
    middleware = WorkspaceSessionMiddleware(session)
    async def handle(request):
        return "ok"
    for name in ("web_search", "web_fetch"):
        await middleware.awrap_tool_call(SimpleNamespace(tool_call={"name": name, "args": {}}), handle)
    await middleware.aafter_agent({}, object())
    assert session.ensures == 0
    assert session.finished["has_mutations"] is False
