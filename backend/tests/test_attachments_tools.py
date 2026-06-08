from pathlib import Path

from langgraph.types import Command

from app.attachments.models import AttachmentRecord
from app.attachments.store import AttachmentStore, utc_now
from app.attachments.tools import build_attachment_tools


def seed_attachment(store: AttachmentStore, tmp_path: Path) -> None:
    extracted = tmp_path / "thread-a" / "att_1" / "extracted.txt"
    extracted.parent.mkdir(parents=True)
    extracted.write_text("attachment text", encoding="utf-8")
    now = utc_now()
    store.upsert(
        AttachmentRecord(
            attachment_id="att_1",
            thread_id="thread-a",
            message_id=None,
            original_name="notes.md",
            display_name="notes.md",
            kind="text",
            mime_type="text/markdown",
            size_bytes=15,
            sha256="hash",
            status="ready",
            storage_path="thread-a/att_1/original",
            thumbnail_path=None,
            extracted_text_path="thread-a/att_1/extracted.txt",
            page_count=None,
            char_count=15,
            model_input_mode="text",
            error_message=None,
            created_at=now,
            updated_at=now,
            deleted_at=None,
        )
    )


def test_attachment_tools_list_read_rename_and_soft_delete(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    seed_attachment(store, tmp_path)
    tools = {
        tool.name: tool
        for tool in build_attachment_tools(store=store, storage_root=tmp_path)
    }

    listed = tools["list_attachments"].invoke({"thread_id": "thread-a"})
    assert "notes.md" in listed

    read = tools["read_attachment"].invoke(
        {"thread_id": "thread-a", "attachment_id": "att_1"}
    )
    assert "attachment text" in str(read)

    renamed = tools["rename_attachment"].invoke(
        {
            "thread_id": "thread-a",
            "attachment_id": "att_1",
            "display_name": "renamed.md",
        }
    )
    assert "renamed.md" in str(renamed)

    deleted = tools["delete_attachment"].invoke(
        {"thread_id": "thread-a", "attachment_id": "att_1"}
    )
    assert isinstance(deleted, Command)
    assert store.get("thread-a", "att_1").status == "deleted"
