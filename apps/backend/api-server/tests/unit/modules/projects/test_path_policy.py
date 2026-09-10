from __future__ import annotations

from uuid import uuid4

import pytest

from src.modules.common.exceptions import WorkspaceSelectionInvalid
from src.modules.projects.workspace.path_policy import WorkspacePathPolicy


def test_canonicalize_existing_directory_keeps_parent_path_private(tmp_path) -> None:
    selected = tmp_path / "private-marker-9132" / "bridge-study"
    selected.mkdir(parents=True)

    root = WorkspacePathPolicy().canonicalize_selected_directory(str(selected))

    assert root.private_path == selected.resolve()
    assert root.private_key == str(selected.resolve()).casefold()
    assert root.display_name == "bridge-study"
    assert root.display_path == "…/bridge-study"
    assert "private-marker-9132" not in root.display_path


@pytest.mark.parametrize("selected_path", ["relative-workspace", "missing-workspace"])
def test_canonicalize_rejects_nonexistent_or_relative_directory(selected_path: str) -> None:
    with pytest.raises(WorkspaceSelectionInvalid) as error:
        WorkspacePathPolicy().canonicalize_selected_directory(selected_path)

    assert "relative-workspace" not in str(error.value)
    assert "missing-workspace" not in str(error.value)


def test_canonicalize_rejects_a_file(tmp_path) -> None:
    selected = tmp_path / "private-marker-7134.txt"
    selected.write_text("not a directory", encoding="utf-8")

    with pytest.raises(WorkspaceSelectionInvalid):
        WorkspacePathPolicy().canonicalize_selected_directory(str(selected))


def test_allocate_managed_root_uses_only_the_project_uuid(tmp_path) -> None:
    project_id = uuid4()

    root = WorkspacePathPolicy().allocate_managed_root(tmp_path, project_id)

    assert root.private_path == tmp_path / "projects" / str(project_id) / "workspace"
    assert root.private_key == str(root.private_path.resolve()).casefold()
    assert root.display_name == "workspace"
    assert root.display_path == "…/workspace"
