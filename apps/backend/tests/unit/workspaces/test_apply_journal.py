from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest

from src.modules.workspaces.enums import WorkspaceChangeKind
from src.modules.workspaces.filesystem.apply_journal import (
    ApplyOperation,
    WorkspaceApplyError,
    WorkspaceApplyExecutor,
)


def test_apply_executor_mutates_one_file_at_a_time_and_cleans_its_backups(tmp_path: Path) -> None:
    executor = WorkspaceApplyExecutor()
    changeset_id = uuid4()
    target = tmp_path / "source.txt"
    target.write_bytes(b"baseline")
    modify = ApplyOperation(
        0,
        WorkspaceChangeKind.MODIFY,
        "source.txt",
        b"changed",
        baseline_sha256=sha256(b"baseline").hexdigest(),
        result_sha256=sha256(b"changed").hexdigest(),
    )

    executor.apply(tmp_path, changeset_id, modify)

    assert target.read_bytes() == b"changed"
    assert list(tmp_path.glob(".opendesign-apply-*.backup"))
    executor.cleanup(tmp_path, changeset_id, modify)
    assert not list(tmp_path.glob(".opendesign-apply-*"))

    add = ApplyOperation(
        1,
        WorkspaceChangeKind.ADD,
        "added.txt",
        b"added",
        result_sha256=sha256(b"added").hexdigest(),
    )
    executor.apply(tmp_path, changeset_id, add)
    assert (tmp_path / "added.txt").read_bytes() == b"added"

    delete = ApplyOperation(
        2,
        WorkspaceChangeKind.DELETE,
        "added.txt",
        None,
        baseline_sha256=sha256(b"added").hexdigest(),
    )
    executor.apply(tmp_path, changeset_id, delete)
    assert not (tmp_path / "added.txt").exists()
    executor.cleanup(tmp_path, changeset_id, delete)


def test_apply_executor_refuses_a_preexisting_reserved_artifact(tmp_path: Path) -> None:
    executor = WorkspaceApplyExecutor()
    changeset_id = uuid4()
    (tmp_path / "source.txt").write_bytes(b"baseline")
    (tmp_path / f".opendesign-apply-{changeset_id}-0.backup").write_text(
        "unexpected", encoding="utf-8"
    )

    with pytest.raises(WorkspaceApplyError):
        executor.apply(
            tmp_path,
            changeset_id,
            ApplyOperation(
                0,
                WorkspaceChangeKind.MODIFY,
                "source.txt",
                b"changed",
                baseline_sha256=sha256(b"baseline").hexdigest(),
                result_sha256=sha256(b"changed").hexdigest(),
            ),
        )


def test_apply_executor_recovers_an_uncommitted_modify_to_the_exact_baseline(
    tmp_path: Path,
) -> None:
    executor = WorkspaceApplyExecutor()
    changeset_id = uuid4()
    target = tmp_path / "source.txt"
    target.write_bytes(b"baseline")
    operation = ApplyOperation(
        0,
        WorkspaceChangeKind.MODIFY,
        "source.txt",
        b"changed",
        baseline_sha256=sha256(b"baseline").hexdigest(),
        result_sha256=sha256(b"changed").hexdigest(),
    )

    executor.apply(tmp_path, changeset_id, operation)
    executor.rollback(tmp_path, changeset_id, operation)

    assert target.read_bytes() == b"baseline"
    assert not list(tmp_path.glob(".opendesign-apply-*"))


def test_apply_executor_recovers_uncommitted_add_and_delete_without_mixing_files(
    tmp_path: Path,
) -> None:
    executor = WorkspaceApplyExecutor()
    changeset_id = uuid4()
    added = ApplyOperation(
        0,
        WorkspaceChangeKind.ADD,
        "added.bin",
        b"result",
        result_sha256=sha256(b"result").hexdigest(),
    )
    deleted = ApplyOperation(
        1,
        WorkspaceChangeKind.DELETE,
        "deleted.txt",
        None,
        baseline_sha256=sha256(b"baseline").hexdigest(),
    )
    (tmp_path / "deleted.txt").write_bytes(b"baseline")

    executor.apply(tmp_path, changeset_id, added)
    executor.apply(tmp_path, changeset_id, deleted)
    executor.rollback(tmp_path, changeset_id, deleted)
    executor.rollback(tmp_path, changeset_id, added)

    assert not (tmp_path / "added.bin").exists()
    assert (tmp_path / "deleted.txt").read_bytes() == b"baseline"
    assert not list(tmp_path.glob(".opendesign-apply-*"))
