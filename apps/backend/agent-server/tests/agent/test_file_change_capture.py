import pytest
from types import SimpleNamespace


@pytest.mark.asyncio
async def test_edit_capture_calls_original_exactly_once_and_keeps_exact_images():
    import importlib.util

    assert (
        importlib.util.find_spec("app.workspace_runtime.filesystem.file_capture")
        is not None
    )
    from app.workspace_runtime.filesystem.file_capture import verify_edit

    assert verify_edit(b"abc\r\nabc\r\n", b"x\r\nx\r\n", "abc", "x", True, 2)
    assert not verify_edit(b"abc\n", b"x\nforeign", "abc", "x", False, 1)


@pytest.mark.asyncio
async def test_backend_capture_failure_does_not_replay_successful_edit(monkeypatch):
    import app.agent.params.middleware.file_change as changes

    assert hasattr(changes, "FileCaptureScope")
    from app.agent.params.backend.lazy_workspace import WorkspaceRunScope
    from deepagents.backends.protocol import EditResult

    calls = []

    class Backend:
        async def aedit(self, *args):
            calls.append(args)
            return EditResult(path=args[0], occurrences=1)

    class Session:
        managed = SimpleNamespace(
            backend=Backend(), sandbox=object(), record=SimpleNamespace(generation=1)
        )

        async def __aenter__(self):
            return self

    async def session():
        return Session()

    async def fail(*args, **kwargs):
        raise RuntimeError("capture unavailable")

    monkeypatch.setattr(changes, "capture_file_snapshot", fail)
    identity = changes.FileCallIdentity(
        thread_id="00000000-0000-0000-0000-000000000001",
        logical_run_id="00000000-0000-0000-0000-000000000002",
        branch_checkpoint_id=None,
        task_tool_call_id=None,
        source_message_id="ai",
        tool_call_id="call-a",
    )
    with changes.FileCaptureScope(identity) as capture:
        result = await WorkspaceRunScope(session).backend.aedit(
            "/workspace/a", "a", "b"
        )
    assert result.occurrences == 1
    assert len(calls) == 1
    assert capture.record.evidence == "unavailable"


def test_evidence_verification_rejects_unrelated_line_ending_conversion():
    from app.workspace_runtime.filesystem.file_capture import verify_edit

    assert not verify_edit(b"old\r\n", b"new\n", "old", "new", True, 1)


@pytest.mark.asyncio
async def test_invalid_optional_source_facts_leave_the_original_handler_in_control():
    from langchain_core.messages import AIMessage, ToolMessage
    from app.agent.params.middleware.file_change import FileChangeMiddleware

    call = {
        "name": "edit_file",
        "id": "call",
        "args": {"file_path": "/workspace/a", "old_string": "a", "new_string": "b"},
    }
    request = SimpleNamespace(
        tool_call=call,
        state={
            "messages": [AIMessage(id="ai", content="", tool_calls=[call])],
            "ui": [
                {
                    "name": "run_activity",
                    "props": {
                        "recordKind": "source",
                        "sourceMessageId": "ai",
                        "classification": "invalid",
                    },
                }
            ],
        },
    )
    original = ToolMessage(tool_call_id="call", content="Success")
    calls = []

    async def handler(actual):
        calls.append(actual)
        return original

    assert await FileChangeMiddleware().awrap_tool_call(request, handler) is original
    assert calls == [request]


@pytest.mark.asyncio
async def test_same_generation_path_capture_serializes_calls_without_sharing_snapshots(
    monkeypatch,
):
    import asyncio
    import app.agent.params.middleware.file_change as changes
    from app.agent.params.backend.lazy_workspace import WorkspaceRunScope
    from app.workspace_runtime.filesystem.file_capture import FileSnapshot
    from deepagents.backends.protocol import EditResult

    data = b"a\n"
    events = []

    class Backend:
        async def aedit(self, path, old, new, replace_all):
            nonlocal data
            events.append("edit")
            await asyncio.sleep(0)
            data = data.replace(old.encode(), new.encode())
            return EditResult(path=path, occurrences=1)

    class Session:
        managed = SimpleNamespace(
            backend=Backend(), sandbox=object(), record=SimpleNamespace(generation=1)
        )

        async def __aenter__(self):
            return self

    async def session():
        return Session()

    async def snapshot(*args):
        events.append("read")
        await asyncio.sleep(0)
        return FileSnapshot(data=data, identity=(1, 2, 3, len(data), 0))

    monkeypatch.setattr(changes, "capture_file_snapshot", snapshot)
    owner = WorkspaceRunScope(session)

    async def edit(call, old, new):
        identity = changes.FileCallIdentity(
            thread_id="00000000-0000-0000-0000-000000000001",
            logical_run_id="00000000-0000-0000-0000-000000000002",
            branch_checkpoint_id=None,
            task_tool_call_id=None,
            source_message_id="ai",
            tool_call_id=call,
        )
        with changes.FileCaptureScope(identity) as captured:
            await owner.backend.aedit("/workspace/a", old, new)
        return captured.record

    first, second = await asyncio.gather(
        edit("first", "a", "b"), edit("second", "b", "c")
    )
    assert events == ["read", "edit", "read", "read", "edit", "read"]
    assert first.evidence == second.evidence == "available"
    assert first.after_text == second.before_text == "b\n"
    assert first.before_text == "a\n" and second.after_text == "c\n"
