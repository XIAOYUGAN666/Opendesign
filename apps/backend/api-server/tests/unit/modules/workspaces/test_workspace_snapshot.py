from __future__ import annotations

import os
from uuid import uuid4

import pytest

from src.modules.workspaces.filesystem.blob_store import BlobStore
from src.modules.workspaces.filesystem.limits import WorkspaceLimitExceeded, WorkspaceLimits
from src.modules.workspaces.filesystem.path_policy import WorkspacePathInvalid, WorkspacePathPolicy
from src.modules.workspaces.filesystem.snapshot import (
    WorkspaceSnapshotCapturer,
    WorkspaceSnapshotChanged,
)


@pytest.mark.parametrize(
    "relative_path",
    [
        "/absolute.txt",
        "C:/drive.txt",
        "\\\\server\\share.txt",
        "\\\\?\\C:\\device.txt",
        "../escape.txt",
        "folder/../escape.txt",
        "folder/name:stream.txt",
        "folder/CON.txt",
        "folder/trailing. ",
        "folder/has\x00nul.txt",
    ],
)
def test_workspace_path_policy_rejects_windows_unsafe_relative_paths(relative_path: str) -> None:
    with pytest.raises(WorkspacePathInvalid):
        WorkspacePathPolicy().validate_relative_path(relative_path)


def test_capture_excludes_sensitive_content_and_orders_a_casefolded_manifest(tmp_path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "z.txt").write_bytes(b"z")
    (workspace / "A.txt").write_bytes(b"a")
    (workspace / ".env").write_text("secret", encoding="utf-8")
    (workspace / ".git").mkdir()
    (workspace / ".git" / "config").write_text("secret", encoding="utf-8")
    (workspace / "node_modules").mkdir()
    (workspace / "node_modules" / "package.js").write_text("ignored", encoding="utf-8")
    store = BlobStore(tmp_path / "private-data")

    manifest = WorkspaceSnapshotCapturer(store).capture(workspace, snapshot_id=uuid4())

    assert [entry.relative_path for entry in manifest.entries] == ["A.txt", "z.txt"]
    assert all(".env" not in entry.relative_path for entry in manifest.entries)
    assert all(".git" not in entry.relative_path for entry in manifest.entries)
    assert all("node_modules" not in entry.relative_path for entry in manifest.entries)
    assert manifest.manifest_digest


def test_capture_allows_a_managed_workspace_nested_below_the_private_data_root(tmp_path) -> None:
    data_root = tmp_path / "api-data"
    workspace = data_root / "workspaces" / "workspace-id" / "workspace"
    workspace.mkdir(parents=True)
    (workspace / "input.txt").write_bytes(b"managed baseline")

    manifest = WorkspaceSnapshotCapturer(BlobStore(data_root)).capture(
        workspace, snapshot_id=uuid4()
    )

    assert [entry.relative_path for entry in manifest.entries] == ["input.txt"]


def test_capture_rejects_casefold_collisions_and_limit_overflow_without_committed_blobs(
    tmp_path,
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "A.txt").write_bytes(b"a")
    (workspace / "a.txt").write_bytes(b"a")
    store = BlobStore(tmp_path / "private-data")

    if len(list(workspace.iterdir())) < 2:
        pytest.skip("the filesystem denied a casefold-collision fixture")
    with pytest.raises(WorkspacePathInvalid):
        WorkspaceSnapshotCapturer(store).capture(workspace, snapshot_id=uuid4())

    assert not list((tmp_path / "private-data").rglob("*.blob"))

    collision_free = tmp_path / "collision-free"
    collision_free.mkdir()
    (collision_free / "large.txt").write_bytes(b"four")
    with pytest.raises(WorkspaceLimitExceeded):
        WorkspaceSnapshotCapturer(
            BlobStore(tmp_path / "other-private-data"),
            limits=WorkspaceLimits(
                max_files=1,
                max_file_bytes=3,
                max_snapshot_bytes=3,
                max_relative_path_bytes=1024,
            ),
        ).capture(collision_free, snapshot_id=uuid4())


@pytest.mark.parametrize("mutation", ["modify", "add", "delete", "replace"])
def test_capture_rejects_a_mutated_workspace_and_removes_staged_blobs(
    tmp_path, mutation: str
) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    source = workspace / "source.txt"
    source.write_bytes(b"before")
    store = BlobStore(tmp_path / "private-data")

    def mutate_between_passes() -> None:
        if mutation == "modify":
            source.write_bytes(b"after")
        elif mutation == "add":
            (workspace / "added.txt").write_bytes(b"added")
        elif mutation == "delete":
            source.unlink()
        else:
            replacement = workspace / "replacement.txt"
            replacement.write_bytes(b"replacement")
            os.replace(replacement, source)

    with pytest.raises(WorkspaceSnapshotChanged):
        WorkspaceSnapshotCapturer(store, before_second_enumeration=mutate_between_passes).capture(
            workspace,
            snapshot_id=uuid4(),
        )

    assert not list((tmp_path / "private-data").rglob("*.blob"))
    assert not list((tmp_path / "private-data").rglob("*.tmp"))


def test_capture_rejects_a_same_size_mutation_even_when_metadata_is_restored(tmp_path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    source = workspace / "source.txt"
    source.write_bytes(b"before")
    original = source.stat()
    store = BlobStore(tmp_path / "private-data")

    def mutate_between_passes() -> None:
        source.write_bytes(b"after!")
        os.utime(source, ns=(original.st_atime_ns, original.st_mtime_ns))

    with pytest.raises(WorkspaceSnapshotChanged):
        WorkspaceSnapshotCapturer(store, before_second_enumeration=mutate_between_passes).capture(
            workspace,
            snapshot_id=uuid4(),
        )

    assert not list((tmp_path / "private-data").rglob("*.blob"))


def test_capture_never_follows_a_symlink_or_symlink_parent(tmp_path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    outside = tmp_path / f"outside-{uuid4()}"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")
    linked_file = workspace / "linked-file"
    linked_directory = workspace / "linked-directory"
    try:
        os.symlink(outside / "secret.txt", linked_file)
        os.symlink(outside, linked_directory, target_is_directory=True)
    except OSError as error:
        pytest.skip(f"the operating system denied the symlink test fixture: {error.winerror}")

    manifest = WorkspaceSnapshotCapturer(BlobStore(tmp_path / "private-data")).capture(
        workspace,
        snapshot_id=uuid4(),
    )

    assert all("linked" not in entry.relative_path for entry in manifest.entries)
