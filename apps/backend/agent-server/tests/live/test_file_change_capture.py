"""Opt-in bounded synthetic-file proof against the real E2B backend."""

import os
from types import SimpleNamespace
from uuid import uuid4

import pytest
from e2b import AsyncSandbox
from app.agent.params.backend.lazy_workspace import WorkspaceRunScope
from app.agent.params.middleware.file_change import FileCaptureScope, FileCallIdentity
from app.workspace_runtime.sandbox.e2b import create_execution_backend
from app.workspace_runtime.filesystem.file_capture import capture_file_snapshot

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_FILE_CHANGE_CAPTURE_LIVE") != "1",
    reason="explicit real E2B synthetic-file gate",
)


@pytest.mark.asyncio
async def test_real_authorized_edit_has_exact_before_after_and_independent_history():
    sandbox = await AsyncSandbox.create(timeout=120)
    try:
        await sandbox.files.make_dir("/workspace")
        await sandbox.files.write("/workspace/ui-evidence.txt", b"old\r\nold\r\n")
        backend = create_execution_backend(sandbox)

        class Session:
            managed = SimpleNamespace(
                sandbox=sandbox, backend=backend, record=SimpleNamespace(generation=1)
            )

            async def __aenter__(self):
                return self

        async def session():
            return Session()

        scope = WorkspaceRunScope(session)
        identity = FileCallIdentity(
            thread_id=uuid4(),
            logical_run_id=uuid4(),
            branch_checkpoint_id=None,
            task_tool_call_id=None,
            source_message_id="live-source",
            tool_call_id="live-call",
        )
        with FileCaptureScope(identity) as capture:
            result = await scope.backend.aedit(
                "/workspace/ui-evidence.txt", "old", "new", True
            )
        assert result.error is None
        assert result.occurrences == 2
        assert capture.record.evidence == "available", getattr(
            capture.record, "reason", "missing"
        )
        assert capture.record.before_text == "old\r\nold\r\n"
        assert capture.record.after_text == "new\r\nnew\r\n"
        first = capture.record
        with FileCaptureScope(
            identity.model_copy(update={"tool_call_id": "second-call"})
        ) as second:
            await scope.backend.aedit(
                "/workspace/ui-evidence.txt", "new", "final", True
            )
        assert second.record.before_text == first.after_text
        assert first.after_text == "new\r\nnew\r\n"
        # A writer outside this call changes the file between its captures.
        executions = []

        class InterferedBackend:
            async def aedit(self, *args):
                executions.append(args)
                await sandbox.files.write(
                    "/workspace/ui-evidence.txt", "final\nforeign\n"
                )
                return await backend.aedit(*args)

        Session.managed = SimpleNamespace(
            sandbox=sandbox,
            backend=InterferedBackend(),
            record=SimpleNamespace(generation=1),
        )
        with FileCaptureScope(
            identity.model_copy(update={"tool_call_id": "conflict-call"})
        ) as conflict:
            result = await WorkspaceRunScope(session).backend.aedit(
                "/workspace/ui-evidence.txt", "final", "done", True
            )
        assert result.error is None
        assert len(executions) == 1
        assert conflict.record.evidence == "unavailable"
        assert conflict.record.reason == "evidence_conflict"
        # The same SDK reader rejects symlinks and oversized images.
        await sandbox.commands.run(
            "ln -s /workspace/ui-evidence.txt /workspace/ui-evidence-link"
        )
        assert (
            await capture_file_snapshot(sandbox, "/workspace/ui-evidence-link")
        ).reason == "capture_failed"
        await sandbox.files.write("/workspace/ui-large.txt", "x" * (256 * 1024 + 1))
        assert (
            await capture_file_snapshot(sandbox, "/workspace/ui-large.txt")
        ).reason == "too_large"
    finally:
        await sandbox.kill()
