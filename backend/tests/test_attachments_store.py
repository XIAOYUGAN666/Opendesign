from pathlib import Path

import pytest

from app.attachments.models import AttachmentRecord
from app.attachments.storage import AttachmentStorage
from app.attachments.store import AttachmentStore


def test_attachment_store_creates_lists_renames_and_soft_deletes(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    record = AttachmentRecord(
        attachment_id="att_1",
        thread_id="thread-a",
        message_id=None,
        original_name="方案.pdf",
        display_name="方案.pdf",
        kind="pdf",
        mime_type="application/pdf",
        size_bytes=18,
        sha256="abc123",
        status="ready",
        storage_path="thread-a/att_1/original",
        thumbnail_path=None,
        extracted_text_path="thread-a/att_1/extracted.txt",
        page_count=2,
        char_count=120,
        model_input_mode="pdf_file",
        error_message=None,
        created_at="2026-06-08T00:00:00+00:00",
        updated_at="2026-06-08T00:00:00+00:00",
        deleted_at=None,
    )

    store.upsert(record)
    assert [item.attachment_id for item in store.list_thread("thread-a")] == ["att_1"]

    renamed = store.rename("thread-a", "att_1", "结构方案.pdf")
    assert renamed.display_name == "结构方案.pdf"

    deleted = store.soft_delete("thread-a", "att_1")
    assert deleted.status == "deleted"
    assert store.list_thread("thread-a") == []
    assert store.list_thread("thread-a", include_deleted=True)[0].status == "deleted"


def test_attachment_storage_resolves_only_inside_root(tmp_path: Path):
    storage = AttachmentStorage(tmp_path / "files")
    path = storage.attachment_dir("thread-a", "att_1")

    assert path == tmp_path / "files" / "thread-a" / "att_1"

    with pytest.raises(ValueError):
        storage.safe_relative_path("../escape")
