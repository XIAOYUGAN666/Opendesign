from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest

from src.modules.workspaces.filesystem.blob_store import BlobStore, BlobStoreError


def test_blob_store_stages_promotes_reads_and_cleans_only_owned_prefix(tmp_path) -> None:
    store = BlobStore(tmp_path)
    snapshot_id = uuid4()
    entry_id = uuid4()
    key = store.snapshot_entry_key(snapshot_id, entry_id)

    staged = store.stage_stream(key, (part for part in (b"hello", b" world")), max_bytes=11)
    assert not store.exists(key)

    stored = store.promote(staged)
    assert stored.key == key
    assert stored.size_bytes == 11
    assert store.read_exact(key, expected_size=11) == b"hello world"

    unrelated = tmp_path / "unrelated.txt"
    unrelated.write_text("keep", encoding="utf-8")
    store.cleanup_prefix(f"workspace-sync/snapshots/{snapshot_id}")

    assert not store.exists(key)
    assert unrelated.read_text(encoding="utf-8") == "keep"


def test_blob_store_rejects_unowned_keys_and_cleans_failed_staging(tmp_path) -> None:
    store = BlobStore(tmp_path)

    with pytest.raises(BlobStoreError):
        store.stage_stream("../outside", (b"x",), max_bytes=1)
    with pytest.raises(BlobStoreError):
        store.stage_stream(
            f"workspace-sync/snapshots/{uuid4()}/{uuid4()}.blob",
            (b"ab",),
            max_bytes=1,
        )

    assert not list(tmp_path.rglob("*.tmp"))


def test_blob_store_accepts_an_os_redirected_owned_namespace(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    logical_root = tmp_path / "logical-root"
    physical_root = tmp_path / "physical-root"
    logical_root.mkdir()
    (physical_root / "workspace-sync").mkdir(parents=True)
    logical_namespace = logical_root / "workspace-sync"
    physical_namespace = physical_root / "workspace-sync"
    original_resolve = Path.resolve

    def resolve_with_storage_redirect(path: Path, strict: bool = False) -> Path:
        try:
            relative = path.relative_to(logical_namespace)
        except ValueError:
            return original_resolve(path, strict=strict)
        return original_resolve(physical_namespace / relative, strict=strict)

    monkeypatch.setattr(Path, "resolve", resolve_with_storage_redirect)
    store = BlobStore(logical_root)
    key = store.snapshot_entry_key(uuid4(), uuid4())

    assert store.root == physical_root
    staged = store.stage_stream(key, (b"redirected",), max_bytes=10)
    store.promote(staged)

    assert store.read_exact(key, expected_size=10) == b"redirected"


def test_blob_store_owns_task_overlay_blob_keys_and_task_prefixes(tmp_path) -> None:
    store = BlobStore(tmp_path)
    task_id = uuid4()
    entry_id = uuid4()
    key = store.task_overlay_entry_key(task_id, entry_id)

    staged = store.stage_stream(key, (b"draft",), max_bytes=5)
    store.promote(staged)
    assert store.read_exact(key, expected_size=5) == b"draft"

    store.cleanup_prefix(f"workspace-sync/task-overlays/{task_id}")
    assert not store.exists(key)
