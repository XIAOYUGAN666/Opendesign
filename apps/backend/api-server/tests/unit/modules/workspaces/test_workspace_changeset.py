from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

from src.modules.workspaces.enums import WorkspaceChangeKind
from src.modules.workspaces.filesystem.changeset import (
    SnapshotFile,
    WorkspaceChangeSetInvalid,
    WorkspaceChangeSpec,
    revalidate_workspace_changes,
    validate_changeset_operations,
)


def _digest(content: bytes) -> str:
    return sha256(content).hexdigest()


def _snapshot(content: bytes = b"baseline") -> tuple[SnapshotFile, ...]:
    return (
        SnapshotFile(
            relative_path="src/model.py",
            casefolded_path_key="src/model.py",
            sha256=_digest(content),
        ),
    )


def _operation(
    kind: WorkspaceChangeKind,
    relative_path: str,
    *,
    baseline_sha256: str | None = None,
    result_sha256: str | None = None,
    size_bytes: int | None = None,
) -> WorkspaceChangeSpec:
    return WorkspaceChangeSpec(
        kind=kind,
        relative_path=relative_path,
        baseline_sha256=baseline_sha256,
        result_sha256=result_sha256,
        size_bytes=size_bytes,
    )


def test_changeset_validation_accepts_snapshot_matched_modify_delete_and_new_add() -> None:
    snapshot = _snapshot() + (
        SnapshotFile(
            relative_path="src/remove.py",
            casefolded_path_key="src/remove.py",
            sha256=_digest(b"remove"),
        ),
    )
    validate_changeset_operations(
        (
            _operation(
                WorkspaceChangeKind.MODIFY,
                "src/model.py",
                baseline_sha256=snapshot[0].sha256,
                result_sha256=_digest(b"new"),
                size_bytes=3,
            ),
            _operation(
                WorkspaceChangeKind.DELETE,
                "src/remove.py",
                baseline_sha256=snapshot[1].sha256,
            ),
            _operation(
                WorkspaceChangeKind.ADD,
                "src/new.py",
                result_sha256=_digest(b"new"),
                size_bytes=3,
            ),
        ),
        snapshot,
    )


@pytest.mark.parametrize(
    "operation",
    (
        _operation(
            WorkspaceChangeKind.MODIFY,
            "src/model.py",
            baseline_sha256="a" * 64,
            result_sha256="b" * 64,
            size_bytes=1,
        ),
        _operation(
            WorkspaceChangeKind.ADD,
            "src/model.py",
            result_sha256="b" * 64,
            size_bytes=1,
        ),
        _operation(
            WorkspaceChangeKind.ADD,
            "../unsafe.py",
            result_sha256="b" * 64,
            size_bytes=1,
        ),
        _operation(
            WorkspaceChangeKind.ADD,
            "src/new.py",
            result_sha256="b" * 64,
            size_bytes=32 * 1024 * 1024 + 1,
        ),
    ),
)
def test_changeset_validation_rejects_bad_baseline_existing_add_unsafe_path_and_limit(
    operation: WorkspaceChangeSpec,
) -> None:
    with pytest.raises(WorkspaceChangeSetInvalid):
        validate_changeset_operations((operation,), _snapshot())


def test_revalidation_preserves_local_only_files_and_detects_all_target_conflicts(
    tmp_path: Path,
) -> None:
    (tmp_path / "src").mkdir()
    baseline = b"baseline"
    (tmp_path / "src" / "model.py").write_bytes(baseline)
    (tmp_path / "local-only.txt").write_text("untouched", encoding="utf-8")
    snapshot = _snapshot(baseline)
    modify = _operation(
        WorkspaceChangeKind.MODIFY,
        "src/model.py",
        baseline_sha256=snapshot[0].sha256,
        result_sha256=_digest(b"new"),
        size_bytes=3,
    )
    assert revalidate_workspace_changes(tmp_path, (modify,), snapshot) == ()
    assert (tmp_path / "local-only.txt").read_text(encoding="utf-8") == "untouched"

    (tmp_path / "src" / "model.py").write_bytes(b"local change")
    assert revalidate_workspace_changes(tmp_path, (modify,), snapshot)

    (tmp_path / "src" / "model.py").unlink()
    assert revalidate_workspace_changes(tmp_path, (modify,), snapshot)

    (tmp_path / "src" / "New.py").write_text("local add", encoding="utf-8")
    add = _operation(
        WorkspaceChangeKind.ADD,
        "src/new.py",
        result_sha256=_digest(b"new"),
        size_bytes=3,
    )
    assert revalidate_workspace_changes(tmp_path, (add,), snapshot)
