from __future__ import annotations

import base64
import errno
import json
import os
import subprocess
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.agent.coordinator.backends import (
    AttachmentBlobBackend,
    build_coordinator_backend,
    memories_store_namespace,
    project_store_namespace,
)
from app.agent.coordinator.context import OpenDesignRunContext
from app.modules.attachments.models import AttachmentRecord
from app.modules.attachments.storage import AttachmentStorage
from app.modules.attachments.store import AttachmentStore


def _create_directory_link(link: Path, target: Path) -> None:
    if os.name == "nt":
        result = subprocess.run(
            ["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode == 0:
            return
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError as exc:
        if exc.errno in {errno.EACCES, errno.EPERM} or getattr(exc, "winerror", None) == 1314:
            pytest.skip("Directory link creation requires unavailable permissions")
        raise


def _record(tmp_path: Path) -> AttachmentRecord:
    attachment_dir = tmp_path / "thread-a" / "att-1"
    attachment_dir.mkdir(parents=True)
    (attachment_dir / "original.txt").write_text("original attachment", encoding="utf-8")
    (attachment_dir / "extracted.txt").write_text("hello attachment", encoding="utf-8")
    return AttachmentRecord(
        thread_id="thread-a",
        attachment_id="att-1",
        message_id=None,
        original_name="notes.txt",
        display_name="notes.txt",
        kind="text",
        mime_type="text/plain",
        size_bytes=16,
        sha256="abc",
        status="ready",
        storage_path="thread-a/att-1/original.txt",
        thumbnail_path=None,
        extracted_text_path="thread-a/att-1/extracted.txt",
        page_count=None,
        char_count=16,
        model_input_mode="text",
        error_message=None,
        created_at="2026-06-11T00:00:00+00:00",
        updated_at="2026-06-11T00:00:00+00:00",
        deleted_at=None,
    )


def test_attachment_backend_lists_thread_attachments(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(_record(tmp_path))
    backend = AttachmentBlobBackend(store=store, storage_root=tmp_path, thread_id="thread-a")

    result = backend.ls("/attachments/")

    assert result.error is None
    assert result.entries is not None
    assert result.entries == [
        {
            "path": "/attachments/att-1",
            "is_dir": True,
            "size": 16,
            "modified_at": "2026-06-11T00:00:00+00:00",
        }
    ]


def test_attachment_backend_lists_attachment_virtual_files(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(_record(tmp_path))
    backend = AttachmentBlobBackend(store=store, storage_root=tmp_path, thread_id="thread-a")

    result = backend.ls("/attachments/att-1")

    assert result.error is None
    assert result.entries is not None
    assert [entry["path"] for entry in result.entries] == [
        "/attachments/att-1/metadata.json",
        "/attachments/att-1/extracted.txt",
        "/attachments/att-1/original.txt",
    ]
    assert all(entry["is_dir"] is False for entry in result.entries)


def test_attachment_backend_reads_sanitized_metadata(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(_record(tmp_path))
    backend = AttachmentBlobBackend(store=store, storage_root=tmp_path, thread_id="thread-a")

    result = backend.read("/attachments/att-1/metadata.json")

    assert result.error is None
    assert result.file_data is not None
    metadata = json.loads(result.file_data["content"])
    assert metadata["attachment_id"] == "att-1"
    assert metadata["display_name"] == "notes.txt"
    assert metadata["files"] == {
        "extracted_text": "/attachments/att-1/extracted.txt",
        "original": "/attachments/att-1/original.txt",
    }
    assert "storage_path" not in metadata
    assert "extracted_text_path" not in metadata


def test_attachment_backend_reads_extracted_text(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(_record(tmp_path))
    backend = AttachmentBlobBackend(store=store, storage_root=tmp_path, thread_id="thread-a")

    result = backend.read("/attachments/att-1/extracted.txt")

    assert result.error is None
    assert result.file_data is not None
    assert result.file_data["content"] == "hello attachment"
    assert result.file_data["encoding"] == "utf-8"


def test_attachment_backend_reads_text_original_file(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(_record(tmp_path))
    backend = AttachmentBlobBackend(store=store, storage_root=tmp_path, thread_id="thread-a")

    result = backend.read("/attachments/att-1/original.txt")

    assert result.error is None
    assert result.file_data is not None
    assert result.file_data["content"] == "original attachment"


def test_attachment_backend_reads_pdf_original_as_base64(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    record = replace(
        _record(tmp_path),
        original_name="document.pdf",
        display_name="document.pdf",
        kind="pdf",
        mime_type="application/pdf",
        storage_path="thread-a/att-1/original.pdf",
        model_input_mode="pdf",
    )
    pdf_bytes = b"%PDF-1.7\n\xff\x00binary"
    (tmp_path / record.storage_path).write_bytes(pdf_bytes)
    store.upsert(record)
    backend = AttachmentBlobBackend(store=store, storage_root=tmp_path, thread_id="thread-a")

    result = backend.read("/attachments/att-1/original.pdf")

    assert result.error is None
    assert result.file_data is not None
    assert result.file_data["encoding"] == "base64"
    assert base64.b64decode(result.file_data["content"]) == pdf_bytes


def test_attachment_backend_rejects_write_and_edit(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    backend = AttachmentBlobBackend(store=store, storage_root=tmp_path, thread_id="thread-a")

    write = backend.write("/attachments/new.txt", "content")
    edit = backend.edit("/attachments/att-1/extracted.txt", "old", "new")

    assert write.error == "Attachments backend is read-only: /attachments/new.txt"
    assert edit.error == ("Attachments backend is read-only: /attachments/att-1/extracted.txt")


def test_attachment_backend_init_does_not_resolve_storage_root(
    monkeypatch,
    tmp_path: Path,
) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")

    def fail_resolve(self):  # noqa: ANN001 - monkeypatched pathlib method.
        raise AssertionError("resolve should not run during backend construction")

    monkeypatch.setattr(Path, "resolve", fail_resolve)

    AttachmentBlobBackend(store=store, storage_root=tmp_path, thread_id="thread-a")


def test_attachment_storage_normalizes_relative_root_without_weakening_path_safety(
    monkeypatch,
    tmp_path: Path,
) -> None:
    storage_root = tmp_path / "storage"
    work_dir = tmp_path / "work"
    work_dir.mkdir()
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(_record(storage_root))
    monkeypatch.chdir(work_dir)

    relative_root = Path("..") / "storage" / ".." / "storage"
    backend = AttachmentBlobBackend(
        store=store,
        storage_root=relative_root,
        thread_id="thread-a",
    )

    result = backend.read("/attachments/att-1/extracted.txt")

    assert result.error is None
    assert result.file_data is not None
    assert result.file_data["content"] == "hello attachment"
    with pytest.raises(ValueError, match="escapes storage root"):
        AttachmentStorage(relative_root).safe_relative_path("../outside.txt")


def test_attachment_storage_accepts_canonical_paths_through_linked_root(
    tmp_path: Path,
) -> None:
    canonical_root = tmp_path / "canonical-storage"
    expected_path = canonical_root / "thread-a" / "att-1" / "extracted.txt"
    expected_path.parent.mkdir(parents=True)
    expected_path.write_text("linked attachment", encoding="utf-8")
    linked_root = tmp_path / "linked-storage"
    _create_directory_link(linked_root, canonical_root)
    storage = AttachmentStorage(linked_root)

    actual_path = storage.safe_relative_path("thread-a/att-1/extracted.txt")

    assert actual_path == expected_path.resolve()
    assert actual_path.read_text(encoding="utf-8") == "linked attachment"
    with pytest.raises(ValueError, match="escapes storage root"):
        storage.safe_relative_path("../outside.txt")


def test_build_coordinator_backend_returns_composite_backend(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    backend = build_coordinator_backend(
        attachment_store=store,
        attachment_storage_root=tmp_path,
        thread_id="thread-a",
    )

    assert backend.__class__.__name__ == "CompositeBackend"


def test_composite_backend_routes_attachment_reads(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(_record(tmp_path))
    backend = build_coordinator_backend(
        attachment_store=store,
        attachment_storage_root=tmp_path,
        thread_id="thread-a",
    )

    listed = backend.ls("/attachments/")
    read = backend.read("/attachments/att-1/extracted.txt")
    metadata_read = backend.read("/attachments/att-1/metadata.json")

    assert listed.error is None
    assert listed.entries is not None
    assert listed.entries[0]["path"] == "/attachments/att-1"
    assert read.error is None
    assert read.file_data is not None
    assert read.file_data["content"] == "hello attachment"
    assert metadata_read.error is None
    assert metadata_read.file_data is not None
    metadata = json.loads(metadata_read.file_data["content"])
    assert metadata["files"]["extracted_text"] == "/attachments/att-1/extracted.txt"


def test_memories_store_namespace_is_user_scoped() -> None:
    runtime = SimpleNamespace(
        context=OpenDesignRunContext(user_id="user-a", project_id="project-a"),
        server_info=SimpleNamespace(user=SimpleNamespace(identity="server-user")),
    )

    assert memories_store_namespace(runtime) == ("server-user", "memories")


def test_project_store_namespace_changes_with_project_for_same_user() -> None:
    runtime_a = SimpleNamespace(
        context=OpenDesignRunContext(user_id="user-a", project_id="project-a"),
        server_info=SimpleNamespace(user=SimpleNamespace(identity="server-user")),
    )
    runtime_b = SimpleNamespace(
        context=OpenDesignRunContext(user_id="user-a", project_id="project-b"),
        server_info=SimpleNamespace(user=SimpleNamespace(identity="server-user")),
    )

    assert project_store_namespace(runtime_a) == ("server-user", "project-a", "project")
    assert project_store_namespace(runtime_b) == ("server-user", "project-b", "project")


def test_project_store_namespace_supports_mapping_context_when_server_identity_missing() -> None:
    runtime = SimpleNamespace(
        context={"user_id": "user-a"},
        server_info=None,
    )

    assert project_store_namespace(runtime) == ("user-a", "local-project", "project")


def test_server_identity_local_user_still_blocks_context_user_override() -> None:
    runtime = SimpleNamespace(
        context=OpenDesignRunContext(user_id="attacker", project_id="project-a"),
        server_info=SimpleNamespace(user=SimpleNamespace(identity="local-user")),
    )

    assert memories_store_namespace(runtime) == ("local-user", "memories")
    assert project_store_namespace(runtime) == ("local-user", "project-a", "project")
