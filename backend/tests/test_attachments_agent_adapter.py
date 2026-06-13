from __future__ import annotations

import base64

from langchain_core.messages import AIMessage, HumanMessage

from app.attachments.content_blocks import (
    build_attachment_content_blocks,
    project_latest_human_with_attachments,
)


def test_pending_attachment_is_projected_into_latest_human_message(tmp_path):
    extracted = tmp_path / "thread-a" / "att_1" / "extracted.txt"
    extracted.parent.mkdir(parents=True)
    extracted.write_text("attached text", encoding="utf-8")

    projection = project_latest_human_with_attachments(
        [HumanMessage(content="阅读附件")],
        [
            {
                "attachment_id": "att_1",
                "kind": "text",
                "display_name": "notes.md",
                "mime_type": "text/markdown",
                "extracted_text_path": "thread-a/att_1/extracted.txt",
                "status": "ready",
            }
        ],
        [],
        tmp_path,
    )

    human_message = projection.messages[-1]
    assert projection.projected is True
    assert isinstance(human_message, HumanMessage)
    assert isinstance(human_message.content, list)
    assert any(
        part.get("type") == "text" and "attached text" in part.get("text", "")
        for part in human_message.content
    )


def test_pending_attachment_reads_are_projected(tmp_path):
    extracted = tmp_path / "thread-a" / "att_read" / "extracted.txt"
    extracted.parent.mkdir(parents=True)
    extracted.write_text("read attachment text", encoding="utf-8")

    projection = project_latest_human_with_attachments(
        [HumanMessage(content="看刚才读取的附件")],
        [],
        [
            {
                "attachment_id": "att_read",
                "kind": "text",
                "display_name": "readme.txt",
                "mime_type": "text/plain",
                "extracted_text_path": "thread-a/att_read/extracted.txt",
                "status": "ready",
            }
        ],
        tmp_path,
    )

    human_message = projection.messages[-1]
    assert projection.projected is True
    assert isinstance(human_message.content, list)
    assert any(
        part.get("type") == "text" and "read attachment text" in part.get("text", "")
        for part in human_message.content
    )


def test_image_attachment_projects_base64_block_without_checkpointing_bytes(tmp_path):
    image = tmp_path / "thread-a" / "att_img" / "original.png"
    image.parent.mkdir(parents=True)
    image_bytes = b"image bytes"
    image.write_bytes(image_bytes)

    projection = project_latest_human_with_attachments(
        [HumanMessage(content="看图")],
        [
            {
                "attachment_id": "att_img",
                "kind": "image",
                "display_name": "diagram.png",
                "mime_type": "image/png",
                "storage_path": "thread-a/att_img/original.png",
                "status": "ready",
            }
        ],
        [],
        tmp_path,
    )

    human_message = projection.messages[-1]
    assert isinstance(human_message.content, list)
    image_blocks = [
        part
        for part in human_message.content
        if isinstance(part, dict) and part.get("type") == "image"
    ]
    assert image_blocks
    assert image_blocks[0]["mime_type"] == "image/png"
    assert "source_type" not in image_blocks[0]
    assert base64.b64decode(image_blocks[0]["base64"]) == image_bytes


def test_image_attachment_read_failure_does_not_leak_paths(tmp_path):
    blocks = build_attachment_content_blocks(
        "看图",
        [
            {
                "attachment_id": "att_escape",
                "kind": "image",
                "display_name": "escape.png",
                "mime_type": "image/png",
                "storage_path": "../outside.png",
                "status": "ready",
            }
        ],
        tmp_path,
    )

    failure_blocks = [
        part
        for part in blocks
        if isinstance(part, dict) and "读取失败" in part.get("text", "")
    ]
    assert failure_blocks
    assert str(tmp_path) not in failure_blocks[-1]["text"]


def test_missing_human_message_does_not_project(tmp_path):
    pending = [
        {
            "attachment_id": "att_1",
            "kind": "text",
            "display_name": "notes.md",
            "mime_type": "text/markdown",
            "extracted_text_path": "thread-a/att_1/extracted.txt",
            "status": "ready",
        }
    ]

    projection = project_latest_human_with_attachments(
        [AIMessage(content="previous answer")],
        pending,
        [],
        tmp_path,
    )

    assert projection.projected is False
    assert projection.messages == [AIMessage(content="previous answer")]


def test_attachment_read_failure_does_not_leak_paths(tmp_path):
    blocks = build_attachment_content_blocks(
        "read it",
        [
            {
                "attachment_id": "att_escape",
                "kind": "text",
                "display_name": "escape.txt",
                "mime_type": "text/plain",
                "extracted_text_path": "../outside.txt",
                "status": "ready",
            }
        ],
        tmp_path,
    )

    failure_blocks = [
        part
        for part in blocks
        if isinstance(part, dict) and "读取失败" in part.get("text", "")
    ]
    assert failure_blocks
    assert str(tmp_path) not in failure_blocks[-1]["text"]


def test_context_size_ignores_non_text_content_blocks():
    from app.agent.context import estimate_messages_size

    message = HumanMessage(
        content=[
            {"type": "text", "text": "hello"},
            {"type": "image", "source_type": "base64", "data": "A" * 1000000},
            {"type": "image", "content": "A" * 1000000},
            {"type": "file", "content": "A" * 1000000},
            {"content": "world"},
            "!",
        ]
    )

    assert estimate_messages_size([message]) == len("hello\nworld\n!")
