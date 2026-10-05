from __future__ import annotations

from hashlib import sha256

import pytest

from src.modules.workspaces.enums import WorkspaceChangeKind
from src.modules.workspaces.filesystem.changeset import SnapshotFile, WorkspaceChangeSpec
from src.modules.workspaces.filesystem.limits import WorkspaceLimits
from src.modules.workspaces.filesystem.task_overlay import (
    TaskOverlayEntrySpec,
    TaskOverlayError,
    compose_task_overlay,
    validate_task_overlay_content,
    validate_task_overlay_paths,
)


def test_overlay_content_keeps_only_validated_manifest_metadata() -> None:
    content = b"conversation draft"
    digest = sha256(content).hexdigest()

    entry = validate_task_overlay_content(
        "src/model.py",
        content,
        expected_sha256=digest,
    )

    assert entry.relative_path == "src/model.py"
    assert entry.casefolded_path_key == "src/model.py"
    assert entry.sha256 == digest
    assert entry.size_bytes == len(content)
    assert not hasattr(entry, "content")


@pytest.mark.parametrize("relative_path", ["../escape", "src/../../escape", ".env"])
def test_overlay_content_rejects_unsafe_or_excluded_paths(relative_path: str) -> None:
    with pytest.raises(TaskOverlayError):
        validate_task_overlay_content(
            relative_path,
            b"x",
            expected_sha256=sha256(b"x").hexdigest(),
        )


def test_overlay_paths_reject_casefold_collisions() -> None:
    with pytest.raises(TaskOverlayError):
        validate_task_overlay_paths(("src/Model.py", "SRC/model.PY"))


@pytest.mark.parametrize("relative_path", [".env", ".git/config", "src/node_modules/lib.js"])
def test_overlay_paths_reject_excluded_workspace_entries(relative_path: str) -> None:
    with pytest.raises(TaskOverlayError):
        validate_task_overlay_paths((relative_path,))


def test_overlay_content_rejects_oversize_or_mismatched_hash() -> None:
    with pytest.raises(TaskOverlayError):
        validate_task_overlay_content(
            "src/model.py",
            b"too large",
            expected_sha256=sha256(b"too large").hexdigest(),
            limits=WorkspaceLimits(max_file_bytes=2),
        )

    with pytest.raises(TaskOverlayError):
        validate_task_overlay_content(
            "src/model.py",
            b"actual",
            expected_sha256="0" * 64,
        )


def test_overlay_composition_preserves_untouched_files_and_reverts_overlay_only_add() -> None:
    base_sha = sha256(b"base").hexdigest()
    prior_sha = sha256(b"prior overlay").hexdigest()
    next_content = b"next overlay"
    next_sha = sha256(next_content).hexdigest()
    added_sha = sha256(b"temporary add").hexdigest()
    base = (
        SnapshotFile("kept.txt", "kept.txt", sha256(b"kept").hexdigest()),
        SnapshotFile("modified.txt", "modified.txt", base_sha),
    )
    previous = (
        TaskOverlayEntrySpec(
            kind=WorkspaceChangeKind.MODIFY,
            relative_path="modified.txt",
            baseline_sha256=base_sha,
            result_sha256=prior_sha,
            size_bytes=len(b"prior overlay"),
            blob_key="workspace-sync/task-overlays/00000000-0000-0000-0000-000000000001/00000000-0000-0000-0000-000000000011.blob",
        ),
        TaskOverlayEntrySpec(
            kind=WorkspaceChangeKind.ADD,
            relative_path="temporary.txt",
            baseline_sha256=None,
            result_sha256=added_sha,
            size_bytes=len(b"temporary add"),
            blob_key="workspace-sync/task-overlays/00000000-0000-0000-0000-000000000001/00000000-0000-0000-0000-000000000012.blob",
        ),
    )
    operations = (
        WorkspaceChangeSpec(
            kind=WorkspaceChangeKind.MODIFY,
            relative_path="modified.txt",
            baseline_sha256=prior_sha,
            result_sha256=next_sha,
            size_bytes=len(next_content),
        ),
        WorkspaceChangeSpec(
            kind=WorkspaceChangeKind.DELETE,
            relative_path="temporary.txt",
            baseline_sha256=added_sha,
            result_sha256=None,
            size_bytes=None,
        ),
    )

    composed = compose_task_overlay(
        base,
        previous,
        operations,
        staged_blob_keys={"modified.txt": "staged-modified-blob"},
    )

    assert composed == (
        TaskOverlayEntrySpec(
            kind=WorkspaceChangeKind.MODIFY,
            relative_path="modified.txt",
            baseline_sha256=base_sha,
            result_sha256=next_sha,
            size_bytes=len(next_content),
            blob_key="staged-modified-blob",
        ),
    )
