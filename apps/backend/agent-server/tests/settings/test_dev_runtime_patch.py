from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from scripts.patch_dev_runtime import Patch, prepare_patches


def _patch(name: str, before: bytes, after: bytes) -> Patch:
    return Patch(
        name,
        hashlib.sha256(before).hexdigest(),
        hashlib.sha256(after).hexdigest(),
        before,
        after,
    )


def test_installer_prepares_only_exact_source_and_is_idempotent(tmp_path: Path) -> None:
    patch = _patch("checkpoint.py", b"before", b"after")
    target = tmp_path / patch.name
    target.write_bytes(b"before")
    assert prepare_patches(tmp_path, "0.34.0", (patch,)) == [(target, b"after")]
    assert target.read_bytes() == b"before", "validation must not write"
    target.write_bytes(b"after")
    assert prepare_patches(tmp_path, "0.34.0", (patch,)) == []


def test_installer_rejects_unknown_source_before_any_write(tmp_path: Path) -> None:
    first = _patch("first.py", b"original", b"repaired")
    second = _patch("second.py", b"known", b"fixed")
    (tmp_path / first.name).write_bytes(b"original")
    (tmp_path / second.name).write_bytes(b"unexpected local edit")
    with pytest.raises(ValueError, match="source digest"):
        prepare_patches(tmp_path, "0.34.0", (first, second))
    assert (tmp_path / first.name).read_bytes() == b"original"
    assert (tmp_path / second.name).read_bytes() == b"unexpected local edit"


def test_installer_rejects_other_versions(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="version"):
        prepare_patches(tmp_path, "0.36.1", ())


def test_installer_rejects_linked_source(tmp_path: Path) -> None:
    target = tmp_path / "original.py"
    target.write_bytes(b"before")
    link = tmp_path / "checkpoint.py"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("creating test symlinks requires Windows developer mode")
    with pytest.raises(ValueError, match="linked"):
        prepare_patches(tmp_path, "0.34.0", (_patch(link.name, b"before", b"after"),))
