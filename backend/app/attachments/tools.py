from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, StructuredTool
from langgraph.types import Command

from app.attachments.models import AttachmentRecord
from app.attachments.storage import AttachmentStorage
from app.attachments.store import AttachmentStore

ATTACHMENT_TOOL_NAMES = {
    "list_attachments",
    "read_attachment",
    "rename_attachment",
    "delete_attachment",
}


def _snapshot(store: AttachmentStore, thread_id: str) -> list[dict[str, Any]]:
    return [record.to_dict() for record in store.list_thread(thread_id)]


def _find_attachment(
    store: AttachmentStore,
    thread_id: str,
    attachment_id: str,
) -> AttachmentRecord:
    try:
        return store.get(thread_id, attachment_id)
    except KeyError as exc:
        raise ValueError("未找到该附件") from exc


def _format_attachment(record: AttachmentRecord) -> str:
    extra: list[str] = []
    if record.char_count is not None:
        extra.append(f"{record.char_count} 字符")
    if record.page_count is not None:
        extra.append(f"{record.page_count} 页")
    detail = f" ({', '.join(extra)})" if extra else ""
    return f"- {record.display_name} [{record.attachment_id}] {record.kind}/{record.status}{detail}"


def _metadata(*, read_only: bool, risk_level: str) -> dict[str, Any]:
    return {
        "opendesign_tool_group": "attachments",
        "opendesign_attachment_tool": True,
        "read_only": read_only,
        "risk_level": risk_level,
        "requires_confirmation": False,
        "enabled_by_default": True,
    }


def _tool_message(*, content: str, name: str, tool_call_id: str) -> ToolMessage:
    return ToolMessage(content=content, name=name, tool_call_id=tool_call_id)


def build_attachment_tools(
    store: AttachmentStore,
    storage_root: str | Path,
) -> list[StructuredTool]:
    storage = AttachmentStorage(storage_root)

    def list_attachments(thread_id: str) -> str:
        """List attachments available in the current thread."""
        records = store.list_thread(thread_id)
        if not records:
            return "当前线程没有可用附件。"
        lines = ["当前线程附件："]
        lines.extend(_format_attachment(record) for record in records)
        return "\n".join(lines)

    def read_attachment(
        thread_id: str,
        attachment_id: str,
        tool_call_id: Annotated[str, InjectedToolCallId] = "",
    ) -> str | Command:
        """Read extracted attachment text, or queue image attachment input for the model."""
        record = _find_attachment(store, thread_id, attachment_id)
        if record.status == "deleted":
            return "该附件已删除，无法读取。"
        if record.kind == "image":
            content = f"已准备读取图片附件：{record.display_name}。"
            return Command(
                update={
                    "pending_attachment_reads": [record.to_dict()],
                    "thread_attachments_snapshot": _snapshot(store, thread_id),
                    "messages": [
                        _tool_message(
                            content=content,
                            name="read_attachment",
                            tool_call_id=tool_call_id,
                        )
                    ],
                }
            )
        if record.extracted_text_path:
            try:
                return storage.safe_relative_path(record.extracted_text_path).read_text(
                    encoding="utf-8"
                )
            except FileNotFoundError:
                return "附件抽取文本不存在，无法读取。"
            except ValueError:
                return "附件抽取文本路径不安全，无法读取。"
        return "该附件没有可读取的抽取文本。"

    def rename_attachment(thread_id: str, attachment_id: str, display_name: str) -> str:
        """Rename an attachment display name."""
        record = _find_attachment(store, thread_id, attachment_id)
        if record.status == "deleted":
            return "该附件已删除，无法重命名。"
        try:
            updated = store.rename(thread_id, attachment_id, display_name)
        except KeyError as exc:
            raise ValueError("未找到该附件") from exc
        return f"附件已重命名为 {updated.display_name}。"

    def delete_attachment(
        thread_id: str,
        attachment_id: str,
        tool_call_id: Annotated[str, InjectedToolCallId] = "",
    ) -> Command:
        """Soft delete an attachment from the current thread."""
        record = _find_attachment(store, thread_id, attachment_id)
        if record.status == "deleted":
            content = f"附件已删除：{record.display_name}。"
        else:
            try:
                store.soft_delete(thread_id, attachment_id)
            except KeyError as exc:
                raise ValueError("未找到该附件") from exc
            content = f"附件已删除：{record.display_name}。"
        return Command(
            update={
                "thread_attachments_snapshot": _snapshot(store, thread_id),
                "messages": [
                    _tool_message(
                        content=content,
                        name="delete_attachment",
                        tool_call_id=tool_call_id,
                    )
                ],
            }
        )

    tools = [
        StructuredTool.from_function(
            func=list_attachments,
            name="list_attachments",
            description="List attachments for a thread.",
        ),
        StructuredTool.from_function(
            func=read_attachment,
            name="read_attachment",
            description="Read attachment text, or prepare an image attachment for model input.",
        ),
        StructuredTool.from_function(
            func=rename_attachment,
            name="rename_attachment",
            description="Rename an attachment display name.",
        ),
        StructuredTool.from_function(
            func=delete_attachment,
            name="delete_attachment",
            description="Soft delete an attachment from a thread.",
        ),
    ]
    tools[0].metadata = _metadata(read_only=True, risk_level="read")
    tools[1].metadata = _metadata(read_only=True, risk_level="read")
    tools[2].metadata = _metadata(read_only=False, risk_level="high")
    tools[3].metadata = _metadata(read_only=False, risk_level="high")
    return tools
