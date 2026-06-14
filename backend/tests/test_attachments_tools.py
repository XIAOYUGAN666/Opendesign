import asyncio
from pathlib import Path
from typing import Annotated, Any, TypedDict

import pytest
from langchain_core.messages import AIMessage, AnyMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.types import Command
from langgraph_runtime_inmem.queue import _enable_blockbuster

from app.attachments.models import AttachmentRecord
from app.attachments.store import AttachmentStore, utc_now
from app.attachments.tools import ATTACHMENT_TOOL_NAMES, build_attachment_tools
from app.capabilities.factory import build_capability_catalog_from_tools


class AttachmentToolState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    pending_attachment_reads: list[dict[str, Any]]
    thread_attachments_snapshot: list[dict[str, Any]]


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


def invoke_tool(tool, args: dict[str, Any], tool_call_id: str = "tool-call-1"):
    return tool.invoke(
        {
            "name": tool.name,
            "args": args,
            "id": tool_call_id,
            "type": "tool_call",
        }
    )


def run_tool_node(
    store: AttachmentStore,
    tmp_path: Path,
    *,
    tool_name: str,
    args: dict[str, Any],
):
    graph = StateGraph(AttachmentToolState)
    graph.add_node("tools", ToolNode(build_attachment_tools(store, tmp_path)))
    graph.add_edge(START, "tools")
    graph.add_edge("tools", END)
    compiled = graph.compile()

    return compiled.invoke(
        {
            "messages": [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": tool_name,
                            "args": args,
                            "id": f"{tool_name}-call-1",
                        }
                    ],
                )
            ],
            "pending_attachment_reads": [],
            "thread_attachments_snapshot": [],
        }
    )


def test_build_attachment_tools_accepts_positional_arguments(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")

    tools = build_attachment_tools(store, tmp_path)

    assert {tool.name for tool in tools} == {
        "list_attachments",
        "read_attachment",
        "rename_attachment",
        "delete_attachment",
    }


def test_build_attachment_tools_does_not_block_event_loop(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")

    async def build_tools_under_blockbuster() -> None:
        blocker = _enable_blockbuster()
        try:
            build_attachment_tools(store, tmp_path)
        finally:
            blocker.deactivate()

    asyncio.run(build_tools_under_blockbuster())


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

    read = invoke_tool(
        tools["read_attachment"],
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

    deleted = invoke_tool(
        tools["delete_attachment"],
        {"thread_id": "thread-a", "attachment_id": "att_1"}
    )
    assert isinstance(deleted, Command)
    assert any(isinstance(message, ToolMessage) for message in deleted.update["messages"])
    assert store.get("thread-a", "att_1").status == "deleted"


def test_read_deleted_attachment_returns_unreadable_message(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(make_attachment(status="deleted"))
    tools = tool_map(store, tmp_path)

    read = invoke_tool(
        tools["read_attachment"],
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

    read = invoke_tool(
        tools["read_attachment"],
        {"thread_id": "thread-a", "attachment_id": "att_1"}
    )

    assert isinstance(read, Command)
    assert "pending_attachment_reads" in read.update
    assert "thread_attachments_snapshot" in read.update
    assert any(isinstance(message, ToolMessage) for message in read.update["messages"])
    assert read.update["pending_attachment_reads"][0]["attachment_id"] == "att_1"
    assert read.update["thread_attachments_snapshot"][0]["attachment_id"] == "att_1"


def test_read_non_image_without_extracted_text_returns_message(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(make_attachment(extracted_text_path=None))
    tools = tool_map(store, tmp_path)

    read = invoke_tool(
        tools["read_attachment"],
        {"thread_id": "thread-a", "attachment_id": "att_1"}
    )

    assert "没有可读取的抽取文本" in str(read)


def test_read_image_attachment_is_toolnode_safe(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(
        make_attachment(
            kind="image",
            mime_type="image/png",
            extracted_text_path=None,
        )
    )

    result = run_tool_node(
        store,
        tmp_path,
        tool_name="read_attachment",
        args={"thread_id": "thread-a", "attachment_id": "att_1"},
    )

    assert result["pending_attachment_reads"][0]["attachment_id"] == "att_1"
    assert result["thread_attachments_snapshot"][0]["attachment_id"] == "att_1"
    assert isinstance(result["messages"][-1], ToolMessage)
    assert result["messages"][-1].name == "read_attachment"


def test_delete_attachment_is_toolnode_safe(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    seed_attachment(store, tmp_path)

    result = run_tool_node(
        store,
        tmp_path,
        tool_name="delete_attachment",
        args={"thread_id": "thread-a", "attachment_id": "att_1"},
    )

    assert store.get("thread-a", "att_1").status == "deleted"
    assert result["thread_attachments_snapshot"] == []
    assert isinstance(result["messages"][-1], ToolMessage)
    assert result["messages"][-1].name == "delete_attachment"


def test_rename_missing_attachment_raises_stable_value_error(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    tools = tool_map(store, tmp_path)

    with pytest.raises(ValueError, match="未找到该附件"):
        tools["rename_attachment"].invoke(
            {
                "thread_id": "thread-a",
                "attachment_id": "missing",
                "display_name": "renamed.md",
            }
        )


def test_delete_missing_attachment_raises_stable_value_error(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    tools = tool_map(store, tmp_path)

    with pytest.raises(ValueError, match="未找到该附件"):
        invoke_tool(
            tools["delete_attachment"],
            {"thread_id": "thread-a", "attachment_id": "missing"}
        )


def test_rename_deleted_attachment_returns_unavailable_message(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(make_attachment(status="deleted"))
    tools = tool_map(store, tmp_path)

    renamed = tools["rename_attachment"].invoke(
        {
            "thread_id": "thread-a",
            "attachment_id": "att_1",
            "display_name": "renamed.md",
        }
    )

    assert "已删除" in renamed
    assert "无法" in renamed
    assert store.get("thread-a", "att_1").display_name == "notes.md"


def test_delete_deleted_attachment_is_idempotent(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    store.upsert(make_attachment(status="deleted"))
    tools = tool_map(store, tmp_path)

    deleted = invoke_tool(
        tools["delete_attachment"],
        {"thread_id": "thread-a", "attachment_id": "att_1"}
    )

    assert isinstance(deleted, Command)
    assert deleted.update["thread_attachments_snapshot"] == []
    assert "已删除" in deleted.update["messages"][0].content


def test_attachment_tool_registry_metadata(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    registry = build_capability_catalog_from_tools(
        builtin_tools=build_attachment_tools(store, tmp_path),
    )

    by_name = registry.descriptors_by_name()
    assert set(ATTACHMENT_TOOL_NAMES).issubset(by_name)
    for name in ATTACHMENT_TOOL_NAMES:
        descriptor = by_name[name]
        assert descriptor.group == "attachments"
        assert descriptor.enabled_by_default is True
        assert descriptor.requires_confirmation is False

    assert by_name["list_attachments"].read_only is True
    assert by_name["list_attachments"].risk_level == "read"
    assert by_name["read_attachment"].read_only is True
    assert by_name["read_attachment"].risk_level == "read"
    assert by_name["rename_attachment"].read_only is False
    assert by_name["rename_attachment"].risk_level == "high"
    assert by_name["delete_attachment"].read_only is False
    assert by_name["delete_attachment"].risk_level == "high"


def test_mcp_tool_with_attachment_name_is_not_reclassified():
    registry = build_capability_catalog_from_tools(
        mcp_tools=[
            StructuredTool.from_function(
                func=lambda thread_id: thread_id,
                name="read_attachment",
                description="Remote MCP tool with a colliding name.",
            )
        ],
    )

    descriptor = registry.descriptors_by_name()["read_attachment"]
    assert descriptor.source == "mcp"
    assert descriptor.group == "mcp"
