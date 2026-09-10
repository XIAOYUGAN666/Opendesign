from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.modules.projects.schemas import (
    ProjectCreate,
    ProjectPatch,
    ProjectView,
    WorkspaceBindingView,
    WorkspaceFolderIntentCreate,
)


def test_linked_create_requires_an_intent_and_serializes_only_safe_workspace_data() -> None:
    intent_id = uuid4()
    project_id = uuid4()
    binding_id = uuid4()

    request = ProjectCreate(kind="linked", workspace_intent_id=intent_id)
    response = ProjectView(
        id=project_id,
        name="Bridge Study",
        kind="linked",
        status="active",
        sort_order=0,
        primary_workspace=WorkspaceBindingView(
            id=binding_id,
            kind="linked",
            display_name="bridge-study",
            display_path="…/bridge-study",
            status="active",
            binding_version=1,
            sync_policy_version=1,
            last_validated_at=None,
        ),
    )

    assert request.workspace_intent_id == intent_id
    serialized = response.model_dump(by_alias=True, mode="json")
    assert serialized["primaryWorkspace"]["displayPath"] == "…/bridge-study"
    assert "canonicalRootPrivate" not in str(serialized)
    assert "selectedPath" not in str(serialized)


@pytest.mark.parametrize(
    ("kind", "workspace_intent_id"),
    [("managed", uuid4()), ("linked", None)],
)
def test_create_rejects_an_invalid_kind_and_intent_combination(
    kind: str,
    workspace_intent_id: object,
) -> None:
    with pytest.raises(ValidationError):
        ProjectCreate(kind=kind, workspace_intent_id=workspace_intent_id)


def test_patch_allows_rename_sort_or_one_way_archive_only() -> None:
    assert ProjectPatch(name="Renamed project").name == "Renamed project"
    assert ProjectPatch(sort_order=4).sort_order == 4
    assert ProjectPatch(archive=True).archive is True

    with pytest.raises(ValidationError):
        ProjectPatch()

    with pytest.raises(ValidationError):
        ProjectPatch(archive=False)

    with pytest.raises(ValidationError):
        ProjectPatch(name="Renamed project", archive=True)


def test_internal_folder_intent_request_uses_camel_case_and_rejects_extra_fields() -> None:
    request = WorkspaceFolderIntentCreate(selected_path="C:/private/bridge-study")

    assert request.model_dump(by_alias=True) == {"selectedPath": "C:/private/bridge-study"}

    with pytest.raises(ValidationError):
        WorkspaceFolderIntentCreate(selected_path="C:/private/bridge-study", extra_field=True)
