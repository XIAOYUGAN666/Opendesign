from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.agent.params.middleware.approval.normalizer import (
    ActionNormalizer,
    is_exact_read_only_command,
)
from app.agent.params.middleware.approval.types import (
    ActionNormalizationError,
    ToolIdentity,
)


def call(name: str, args: dict[str, object]) -> dict[str, object]:
    return {"id": "call-1", "name": name, "args": args}


@pytest.mark.parametrize(
    ("name", "args", "kind", "risk"),
    [
        ("ls", {"path": "/workspace"}, "file_read", "read_only"),
        ("read_file", {"file_path": "/skills/guide.md"}, "file_read", "read_only"),
        ("glob", {"pattern": "*.py", "path": "/workspace"}, "file_read", "read_only"),
        ("grep", {"pattern": "needle", "path": "/memories"}, "file_read", "read_only"),
        (
            "write_file",
            {"file_path": "/workspace/result.txt", "content": "raw-secret-sentinel"},
            "file_write",
            "write",
        ),
        (
            "edit_file",
            {
                "file_path": "/workspace/result.txt",
                "old_string": "old-sentinel",
                "new_string": "new-sentinel",
                "replace_all": True,
            },
            "file_write",
            "write",
        ),
        ("execute", {"command": "pwd", "timeout": 3}, "execute", "read_only"),
        ("write_todos", {"todos": []}, "internal", "read_only"),
        (
            "task",
            {
                "description": "查阅知识库中的规范出处",
                "subagent_type": "knowledge-researcher",
            },
            "internal",
            "read_only",
        ),
    ],
)
def test_known_actions_normalize_to_safe_hash_only_payloads(
    name: str, args: dict[str, object], kind: str, risk: str
) -> None:
    action = ActionNormalizer().normalize(call(name, args))

    assert action.kind == kind
    assert action.risk == risk
    serialized = str(action.storage_value())
    assert "raw-secret-sentinel" not in serialized
    assert "old-sentinel" not in serialized
    assert "new-sentinel" not in serialized


@pytest.mark.parametrize(
    ("path", "category"),
    [
        ("workspace/file.txt", "ACTION_PATH_INVALID"),
        ("/workspace2/file.txt", "ACTION_PATH_INVALID"),
        ("/workspace//file.txt", "ACTION_PATH_INVALID"),
        ("/workspace/./file.txt", "ACTION_PATH_INVALID"),
        ("/workspace/../file.txt", "ACTION_PATH_INVALID"),
        ("/workspace\\file.txt", "ACTION_PATH_INVALID"),
        ("/workspace/\x00file.txt", "ACTION_ARGUMENTS_INVALID"),
        ("/tmp/file.txt", "ACTION_PATH_INVALID"),
    ],
)
def test_path_ambiguity_or_unapproved_mount_is_hard_denied(
    path: str, category: str
) -> None:
    with pytest.raises(ActionNormalizationError) as error:
        ActionNormalizer().normalize(
            call("write_file", {"file_path": path, "content": "x"})
        )

    assert error.value.category == category


@pytest.mark.parametrize(
    "tool_call",
    [
        call("write_file", {"file_path": "/workspace/a"}),
        call("read_file", {"file_path": "/workspace/a", "unknown": True}),
        call("execute", {"command": "pwd", "timeout": True}),
        call("grep", {"pattern": "x", "output_mode": "invalid"}),
        call("unknown", {}),
    ],
)
def test_missing_extra_and_invalid_arguments_never_fall_through(
    tool_call: dict[str, object],
) -> None:
    with pytest.raises(ActionNormalizationError):
        ActionNormalizer().normalize(tool_call)


@pytest.mark.parametrize(
    "args",
    [
        {"description": "search"},
        {"description": "search", "subagent_type": "general-purpose"},
        {"description": "search", "subagent_type": "unknown"},
        {
            "description": "search",
            "subagent_type": "knowledge-researcher",
            "extra": True,
        },
        {"description": "", "subagent_type": "knowledge-researcher"},
        {
            "description": "search",
            "subagent_type": "knowledge-researcher",
            "description2": "x",
        },
    ],
)
def test_only_exact_knowledge_task_is_normalizable(args: dict[str, object]) -> None:
    with pytest.raises(ActionNormalizationError):
        ActionNormalizer().normalize(call("task", args))


def test_knowledge_task_identity_hashes_description_without_storing_it() -> None:
    normalizer = ActionNormalizer()
    first = normalizer.normalize(
        call(
            "task",
            {
                "description": "private-query-one",
                "subagent_type": "knowledge-researcher",
            },
        )
    )
    second = normalizer.normalize(
        call(
            "task",
            {
                "description": "private-query-two",
                "subagent_type": "knowledge-researcher",
            },
        )
    )
    assert first.normalized_action_hash != second.normalized_action_hash
    assert "private-query-one" not in str(first.storage_value())
    assert "private-query-two" not in str(second.storage_value())


def test_write_edit_and_execute_identity_change_for_every_sensitive_input() -> None:
    normalizer = ActionNormalizer()
    write = normalizer.normalize(
        call("write_file", {"file_path": "/workspace/a", "content": "one"})
    )
    changed_write = normalizer.normalize(
        call("write_file", {"file_path": "/workspace/a", "content": "two"})
    )
    edit = normalizer.normalize(
        call(
            "edit_file",
            {"file_path": "/workspace/a", "old_string": "one", "new_string": "two"},
        )
    )
    changed_edit = normalizer.normalize(
        call(
            "edit_file",
            {
                "file_path": "/workspace/a",
                "old_string": "one",
                "new_string": "two",
                "replace_all": True,
            },
        )
    )
    execute = normalizer.normalize(call("execute", {"command": "pwd"}))
    changed_execute = normalizer.normalize(call("execute", {"command": "pwd "}))

    assert write.normalized_action_hash != changed_write.normalized_action_hash
    assert edit.normalized_action_hash != changed_edit.normalized_action_hash
    assert execute.normalized_action_hash != changed_execute.normalized_action_hash
    assert changed_execute.risk == "destructive"


def test_only_execute_hashes_the_server_owned_network_mode() -> None:
    normalizer = ActionNormalizer()
    offline_execute = normalizer.normalize(
        call("execute", {"command": "echo work"}), network_mode="offline"
    )
    online_execute = normalizer.normalize(
        call("execute", {"command": "echo work"}), network_mode="online"
    )
    offline_read = normalizer.normalize(
        call("read_file", {"file_path": "/workspace/a"}), network_mode="offline"
    )
    online_read = normalizer.normalize(
        call("read_file", {"file_path": "/workspace/a"}), network_mode="online"
    )

    assert offline_execute.normalized_payload["network"] == "offline"
    assert online_execute.normalized_payload["network"] == "online"
    assert (
        offline_execute.normalized_action_hash != online_execute.normalized_action_hash
    )
    assert offline_read.normalized_action_hash == online_read.normalized_action_hash
    assert is_exact_read_only_command("git diff --stat") is True
    assert is_exact_read_only_command("git diff --stat ") is False


def test_mcp_identity_binds_registry_connector_native_args_and_annotations() -> None:
    entry = SimpleNamespace(
        identity=ToolIdentity("ci_0123456789abcdef0123456789abcdef", "native"),
        adapter_tool_name="ci_0123456789abcdef0123456789abcdef_native",
        annotation_revision="a" * 64,
        risk="write",
    )
    registry = SimpleNamespace(tools_by_adapter_name={entry.adapter_tool_name: entry})
    first = ActionNormalizer().normalize(
        call(entry.adapter_tool_name, {"value": 1}), mcp_registry=registry
    )
    changed_annotation = ActionNormalizer().normalize(
        call(entry.adapter_tool_name, {"value": 1}),
        mcp_registry=SimpleNamespace(
            tools_by_adapter_name={
                entry.adapter_tool_name: SimpleNamespace(
                    **{**entry.__dict__, "annotation_revision": "b" * 64}
                )
            }
        ),
    )

    assert first.kind == "mcp"
    assert first.tool_identity == entry.identity
    assert first.normalized_action_hash != changed_annotation.normalized_action_hash


def test_frozen_plugin_action_keeps_admitted_contract_after_settings_change():
    from types import SimpleNamespace
    from app.agent.params.middleware.approval.types import ToolIdentity

    alias = "test__inspect"
    entry = SimpleNamespace(adapter_tool_name=alias, identity=ToolIdentity("instance.docs", "inspect"))
    binding = {"identity": {"packageId": "test", "sourceIdentity": "official"},
               "nativeToolName": "inspect", "annotationRevision": "annotation",
               "toolApprovalPreference": "prompt", "risk": "read_only", "version": "1.0.0"}
    frozen = SimpleNamespace(tools_by_adapter_name={alias: entry}, action_bindings={alias: binding})
    later = SimpleNamespace(tools_by_adapter_name={alias: entry},
                            action_bindings={alias: {**binding, "version": "2.0.0"}})
    call = {"name": alias, "args": {}, "id": "call"}
    original = ActionNormalizer().normalize(call, mcp_registry=frozen)
    assert original.normalized_payload["toolApprovalPreference"] == "prompt"
    assert original.normalized_action_hash != ActionNormalizer().normalize(call, mcp_registry=later).normalized_action_hash
    assert original.normalized_action_hash == ActionNormalizer().normalize(call, mcp_registry=frozen).normalized_action_hash
