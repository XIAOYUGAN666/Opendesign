from langchain_core.messages import ToolMessage


def test_file_change_artifact_preserves_execution_and_original_artifact():
    import importlib.util

    assert (
        importlib.util.find_spec("app.agent.params.middleware.file_change") is not None
    )
    from app.agent.params.middleware.file_change import attach_file_change

    original = ToolMessage(
        content="Success", tool_call_id="call-a", artifact={"exit_code": 0}
    )
    record = {
        "evidence": "unavailable",
        "reason": "capture_failed",
        "operation": "edit",
        "virtualPath": "/workspace/a.py",
        "identity": {
            "threadId": "00000000-0000-0000-0000-000000000001",
            "logicalRunId": "00000000-0000-0000-0000-000000000002",
            "branchCheckpointId": None,
            "taskToolCallId": None,
            "sourceMessageId": "ai",
            "toolCallId": "call-a",
            "sandboxGeneration": 1,
        },
    }
    wrapped = attach_file_change(original, record)
    assert wrapped.content == original.content
    assert wrapped.status == original.status
    assert wrapped.artifact["originalArtifact"] == original.artifact
    assert wrapped.artifact["fileChange"] == record
    assert original.artifact == {"exit_code": 0}


def test_failed_identity_and_oversized_images_never_enter_public_evidence():
    import pytest
    from pydantic import ValidationError
    from app.agent.params.middleware.file_change import AvailableFileChange

    identity = dict(
        thread_id="00000000-0000-0000-0000-000000000001",
        logical_run_id="00000000-0000-0000-0000-000000000002",
        branch_checkpoint_id=None,
        task_tool_call_id=None,
        source_message_id="ai",
        tool_call_id="call-a",
        sandbox_generation=1,
    )
    with pytest.raises(ValidationError):
        AvailableFileChange(
            identity=identity,
            operation="edit",
            virtual_path="/workspace/a",
            before_text=None,
            after_text="x",
        )
    with pytest.raises(ValidationError):
        AvailableFileChange(
            identity=identity,
            operation="edit",
            virtual_path="/workspace/a",
            before_text="é" * 131073,
            after_text="x",
        )


def test_file_change_never_persists_a_path_escaping_its_virtual_root():
    import pytest
    from pydantic import ValidationError
    from app.agent.params.middleware.file_change import UnavailableFileChange

    identity = dict(
        thread_id="00000000-0000-0000-0000-000000000001",
        logical_run_id="00000000-0000-0000-0000-000000000002",
        branch_checkpoint_id=None,
        task_tool_call_id=None,
        source_message_id="ai",
        tool_call_id="call-a",
        sandbox_generation=1,
    )
    with pytest.raises(ValidationError):
        UnavailableFileChange(
            identity=identity,
            operation="edit",
            virtual_path="/workspace/../private",
            reason="not_public",
        )
