from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from src.agent.workspace.thread_binding import (
    WORKSPACE_METADATA_KEYS,
    UI_PATCH_KEYS,
    ThreadBindingError,
    assert_binding_unchanged,
    binding_filter,
    parse_thread_binding,
    validate_ui_patch,
)


def test_workspace_metadata_has_only_the_locked_wire_keys() -> None:
    assert WORKSPACE_METADATA_KEYS == {
        "graph_id",
        "workspace_id",
        "workspace_binding_version",
        "archived",
        "title",
    }


def test_parse_thread_binding_requires_agent_graph_and_positive_version() -> None:
    workspace_id = uuid4()
    binding = parse_thread_binding(
        {
            "graph_id": "agent",
            "workspace_id": str(workspace_id),
            "workspace_binding_version": 3,
            "archived": False,
            "title": "工程会话",
        }
    )

    assert binding.workspace_id == workspace_id
    assert binding.workspace_binding_version == 3
    assert binding_filter(binding) == {
        "graph_id": "agent",
        "workspace_id": str(workspace_id),
        "workspace_binding_version": 3,
    }

    with pytest.raises(ThreadBindingError, match="graph_id"):
        parse_thread_binding({**binding_filter(binding), "graph_id": "other"})
    with pytest.raises(ThreadBindingError, match="workspace_binding_version"):
        parse_thread_binding({**binding_filter(binding), "workspace_binding_version": 0})
    with pytest.raises(ThreadBindingError, match="workspace_id"):
        parse_thread_binding({**binding_filter(binding), "workspace_id": "not-a-uuid"})


def test_parse_thread_binding_rejects_unknown_keys_and_boolean_versions() -> None:
    workspace_id = str(uuid4())
    metadata = {
        "graph_id": "agent",
        "workspace_id": workspace_id,
        "workspace_binding_version": 1,
    }

    with pytest.raises(ThreadBindingError, match="unsupported"):
        parse_thread_binding({**metadata, "owner": "forged"})
    with pytest.raises(ThreadBindingError, match="workspace_binding_version"):
        parse_thread_binding({**metadata, "workspace_binding_version": True})


def test_ui_patch_allows_only_title_and_archived() -> None:
    assert UI_PATCH_KEYS == {"title", "archived"}
    assert validate_ui_patch({"title": "新标题", "archived": True}) == {
        "title": "新标题",
        "archived": True,
    }

    with pytest.raises(ThreadBindingError, match="only title"):
        validate_ui_patch({"workspace_id": str(uuid4())})
    with pytest.raises(ThreadBindingError, match="archived"):
        validate_ui_patch({"archived": "yes"})


def test_existing_binding_must_match_attempted_binding() -> None:
    workspace_id = uuid4()
    metadata = {
        "graph_id": "agent",
        "workspace_id": str(workspace_id),
        "workspace_binding_version": 2,
    }
    binding = parse_thread_binding(metadata)
    assert isinstance(binding.workspace_id, UUID)

    assert_binding_unchanged(metadata, binding)
    with pytest.raises(ThreadBindingError, match="immutable"):
        assert_binding_unchanged(
            {**metadata, "workspace_id": str(uuid4())},
            binding,
        )
