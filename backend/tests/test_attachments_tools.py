from pathlib import Path

from langgraph.types import Command

from app.attachments.models import AttachmentRecord
from app.attachments.store import AttachmentStore, utc_now
from app.attachments.tools import build_attachment_tools


def make_attachment(
    *,
    attachment_id: str = "att_1",
    thread_id: str = "thread-a",
    display_name: str = "notes.md",
    kind: str = "text",
    mime_type: str = "text/markdown",
    status: str = "ready",
    extracted_text_path: str | None = "thread-a/att_1/extracted.txt",
) -> AttachmentRecord:
    now = utc_now()
    return AttachmentRecord(
        attachment_id=attachment_id,
        thread_id=thread_id,
        message_id=None,
        original_name=display_name,
        display_name=display_name,
        kind=kind,
        mime_type=mime_type,
        size_bytes=15,
        sha256="hash",
        status=status,
        storage_path=f"{thread_id}/{attachment_id}/original",
        thumbnail_path=None,
        extracted_text_path=extracted_text_path,
        page_count=None,
        char_count=15,
        model_input_mode="text",
        error_message=None,
        created_at=now,
        updated_at=now,
        deleted_at=now if status == "deleted" else None,
    )


def seed_attachment(store: AttachmentStore, tmp_path: Path) -> None:
    extracted = tmp_path / "thread-a" / "att_1" / "extracted.txt"
    extracted.parent.mkdir(parents=True)
    extracted.write_text("attachment text", encoding="utf-8")
    store.upsert(make_attachment())


def tool_map(store: AttachmentStore, tmp_path: Path):
    return {tool.name: tool for tool in build_attachment_tools(store, tmp_path)}


def test_build_attachment_tools_accepts_positional_arguments(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")

    tools = build_attachment_tools(store, tmp_path)

    assert {tool.name for tool in tools} == {
        "list_attachments",
        "read_attachment",
        "rename_attachment",
        "delete_attachment",
    }


def test_list_attachments_returns_empty_state_for_empty_thread(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    tools = tool_map(store, tmp_path)

    listed = tools["list_attachments"].invoke({"thread_id": "thread-a"})

    assert "没有可用附件" in listed


def test_attachment_tools_list_and_read_text(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    seed_attachment(store, tmp_path)
    tools = tool_map(store, tmp_path)

    listed = tools["list_attachments"].invoke({"thread_id": "thread-a"})
    assert "notes.md" in listed

    read = tools["read_attachment"].invoke(
        {"thread_id": "thread-a", "attachment_id": "att_1"}
    )
    assert "attachment text" in str(read)


def test_attachment_tools_rename_attachment(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    seed_attachment(store, tmp_path)
    tools = tool_map(store, tmp_path)

    renamed = tools["rename_attachment"].invoke(
        {
            "thread_id": "thread-a",
            "attachment_id": "att_1",
            "display_name": "renamed.md",
        }
    )
    assert "renamed.md" in str(renamed)


def test_attachment_tools_soft_delete_attachment(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    seed_attachment(store, tmp_path)
    tools = tool_map(store, tmp_path)

    deleted = tools["delete_attachment"].invoke(
        {"thread_id": "thread-a", "attachment_id": "att_1"}
    )
    assert isinstance(deleted, Command)
    assert store.get("thread-a", "att_1").status == "deleted"


def test_read_deleted_attachment_returns_unreadable_message(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(make_attachment(status="deleted"))
    tools = tool_map(store, tmp_path)

    read = tools["read_attachment"].invoke(
        {"thread_id": "thread-a", "attachment_id": "att_1"}
    )

    assert "已删除" in str(read)
    assert "无法读取" in str(read)


def test_read_image_attachment_returns_command_update(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(
        make_attachment(
            kind="image",
            mime_type="image/png",
            extracted_text_path=None,
        )
    )
    tools = tool_map(store, tmp_path)

    read = tools["read_attachment"].invoke(
        {"thread_id": "thread-a", "attachment_id": "att_1"}
    )

    assert isinstance(read, Command)
    assert "pending_attachment_reads" in read.update
    assert "thread_attachments_snapshot" in read.update
    assert read.update["pending_attachment_reads"][0]["attachment_id"] == "att_1"
    assert read.update["thread_attachments_snapshot"][0]["attachment_id"] == "att_1"


def test_read_non_image_without_extracted_text_returns_message(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(make_attachment(extracted_text_path=None))
    tools = tool_map(store, tmp_path)

    read = tools["read_attachment"].invoke(
        {"thread_id": "thread-a", "attachment_id": "att_1"}
    )

    assert "没有可读取的抽取文本" in str(read)
