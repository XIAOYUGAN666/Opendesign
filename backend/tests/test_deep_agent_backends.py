from __future__ import annotations

from pathlib import Path

from app.agent.deep.backends import AttachmentBlobBackend, build_deep_agent_backend
from app.attachments.models import AttachmentRecord
from app.attachments.store import AttachmentStore


def _record(tmp_path: Path) -> AttachmentRecord:
    text_path = tmp_path / "thread-a" / "att-1" / "extracted.txt"
    text_path.parent.mkdir(parents=True)
    text_path.write_text("hello attachment", encoding="utf-8")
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
    assert any(info["path"] == "/attachments/att-1/notes.txt" for info in result.entries)


def test_attachment_backend_reads_extracted_text(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(_record(tmp_path))
    backend = AttachmentBlobBackend(store=store, storage_root=tmp_path, thread_id="thread-a")

    result = backend.read("/attachments/att-1/notes.txt")

    assert result.error is None
    assert result.file_data is not None
    assert result.file_data["content"] == "hello attachment"
    assert result.file_data["encoding"] == "utf-8"


def test_build_deep_agent_backend_returns_composite_backend(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    backend = build_deep_agent_backend(
        attachment_store=store,
        attachment_storage_root=tmp_path,
        thread_id="thread-a",
    )

    assert backend.__class__.__name__ == "CompositeBackend"


def test_composite_backend_routes_attachment_reads(tmp_path: Path) -> None:
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(_record(tmp_path))
    backend = build_deep_agent_backend(
        attachment_store=store,
        attachment_storage_root=tmp_path,
        thread_id="thread-a",
    )

    listed = backend.ls("/attachments/")
    read = backend.read("/attachments/att-1/notes.txt")

    assert listed.error is None
    assert listed.entries is not None
    assert listed.entries[0]["path"] == "/attachments/att-1/notes.txt"
    assert read.error is None
    assert read.file_data is not None
    assert read.file_data["content"] == "hello attachment"
