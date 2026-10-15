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


def test_preference_and_configuration_edits_do_not_change_pending_action(monkeypatch):
    from dataclasses import replace
    from app.agent.plugin_runtime.catalog import PluginToolCatalog, plugin_action_binding
    from tests.integration.test_plugin_approval_execution import frozen_fixture
    scope, _, entry, tool_call = frozen_fixture(monkeypatch)
    original = plugin_action_binding(scope, entry.native_tool_name, identity=entry.plugin_identity)
    first = ActionNormalizer().normalize(tool_call, mcp_registry=PluginToolCatalog({entry.adapter_tool_name: entry}).for_scope(scope))
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1, VerifiedToolPreviewV1
    from app.agent.plugin_runtime.run_scope import FrozenPluginConfiguration
    # Later saved settings form a new configuration; the old one remains owned.
    detached = scope.configurations[0]._publication.publication.model_dump(mode="json")
    detached["configurationRevision"] = 99
    detached["configuration"]["revision"] = 99
    later = scope.configurations[0].selection
    later = later.model_copy(update={"revision": 99, "tools": [later.tools[0].model_copy(update={"permission": "allow"})]})
    new_configuration = FrozenPluginConfiguration.capture(VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate(detached)), later)
    assert plugin_action_binding(replace(scope, configurations=(new_configuration,)), entry.native_tool_name, identity=entry.plugin_identity) != original
    changed_live = replace(entry, generation=2, preference_revision=99, approval_preference="block",
                           risk="read_only", annotation_revision="b" * 64)
    second = ActionNormalizer().normalize(tool_call, mcp_registry=PluginToolCatalog({entry.adapter_tool_name: changed_live}).for_scope(scope))
    assert plugin_action_binding(scope, entry.native_tool_name, identity=entry.plugin_identity) == original
    assert first.normalized_action_hash == second.normalized_action_hash
    assert second.normalized_payload["toolApprovalPreference"] == "ask"
    assert second.normalized_payload["pluginBinding"]["configurationRevision"] == 1
    assert second.normalized_payload["pluginBinding"]["toolPreferenceRevision"] == 7
    assert second.risk == first.risk == "unknown"


def test_native_name_without_stable_identity_is_ambiguous_and_disabled_is_denied(monkeypatch):
    from dataclasses import replace
    from app.agent.plugin_runtime.catalog import plugin_action_binding
    from app.agent.plugin_runtime.registry import PluginRuntimeError
    from app.agent.plugin_runtime.run_scope import FrozenPluginConfiguration
    from tests.integration.test_plugin_approval_execution import frozen_fixture
    scope, _, entry, _ = frozen_fixture(monkeypatch)
    with pytest.raises(PluginRuntimeError, match="toolIdentityMismatch"):
        plugin_action_binding(replace(scope, configurations=scope.configurations * 2), entry.native_tool_name)
    preview = scope.configurations[0]._publication
    selection = scope.configurations[0].selection
    selection = selection.model_copy(update={"tools": [selection.tools[0].model_copy(update={"permission": "disabled"})]})
    disabled = replace(scope, configurations=(FrozenPluginConfiguration.capture(preview, selection),))
    with pytest.raises(PluginRuntimeError, match="toolBlocked"):
        plugin_action_binding(disabled, entry.native_tool_name, identity=entry.plugin_identity)
