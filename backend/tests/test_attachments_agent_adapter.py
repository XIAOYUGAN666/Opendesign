import asyncio
import base64
from types import SimpleNamespace

from langchain_core.messages import AIMessage, HumanMessage

from app.agent import graph as agent_graph
from app.agent import nodes as agent_nodes


def _settings(tmp_path):
    return SimpleNamespace(
        default_model="mock:assistant",
        model_policy={
            "default_model": "mock:assistant",
            "complex_model": "mock:assistant",
            "fallback_models": ["mock:assistant"],
            "complexity": {"input_chars_threshold": 120},
        },
        model_retry_policy={
            "max_retries": 0,
            "initial_delay": 0,
            "backoff_factor": 1,
            "max_delay": 0,
        },
        model_auto_fallback=False,
        context_policy={},
        attachment_storage_root=tmp_path,
    )


def _capturing_graph(monkeypatch, tmp_path):
    captured_messages = []

    class CapturingRunnable:
        async def ainvoke(self, messages):
            captured_messages.append(messages)
            return AIMessage(content="saw attachment")

    def fake_bind_tools(model, tools):
        return CapturingRunnable()

    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([], settings=_settings(tmp_path))
    return graph, captured_messages


def test_pending_attachment_is_projected_into_model_call(monkeypatch, tmp_path):
    graph, captured_messages = _capturing_graph(monkeypatch, tmp_path)

    original = tmp_path / "thread-a" / "att_1" / "original"
    original.parent.mkdir(parents=True)
    original.write_text("attached text", encoding="utf-8")
    extracted = tmp_path / "thread-a" / "att_1" / "extracted.txt"
    extracted.write_text("attached text", encoding="utf-8")

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [HumanMessage(content="阅读附件")],
                "pending_attachments": [
                    {
                        "attachment_id": "att_1",
                        "kind": "text",
                        "display_name": "notes.md",
                        "mime_type": "text/markdown",
                        "extracted_text_path": "thread-a/att_1/extracted.txt",
                        "status": "ready",
                    }
                ],
            },
            {"configurable": {"thread_id": "thread-a"}},
        )
    )

    human_messages = [
        message for message in captured_messages[0] if isinstance(message, HumanMessage)
    ]
    assert isinstance(human_messages[-1].content, list)
    assert any(
        part.get("type") == "text" and "attached text" in part.get("text", "")
        for part in human_messages[-1].content
    )
    assert result["messages"][-1].content == "saw attachment"
    assert result["pending_attachments"] == []
    assert result["pending_attachment_reads"] == []
    assert all(
        "attached text" not in str(message.content)
        for message in result["messages"]
        if isinstance(message, HumanMessage)
    )


def test_pending_attachment_reads_are_projected(monkeypatch, tmp_path):
    graph, captured_messages = _capturing_graph(monkeypatch, tmp_path)
    extracted = tmp_path / "thread-a" / "att_read" / "extracted.txt"
    extracted.parent.mkdir(parents=True)
    extracted.write_text("read attachment text", encoding="utf-8")

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [HumanMessage(content="看刚才读取的附件")],
                "pending_attachment_reads": [
                    {
                        "attachment_id": "att_read",
                        "kind": "text",
                        "display_name": "readme.txt",
                        "mime_type": "text/plain",
                        "extracted_text_path": "thread-a/att_read/extracted.txt",
                        "status": "ready",
                    }
                ],
            },
            {"configurable": {"thread_id": "thread-a"}},
        )
    )

    human_messages = [
        message for message in captured_messages[0] if isinstance(message, HumanMessage)
    ]
    assert any(
        part.get("type") == "text" and "read attachment text" in part.get("text", "")
        for part in human_messages[-1].content
    )
    assert result["pending_attachment_reads"] == []


def test_image_attachment_projects_base64_block_without_checkpointing_bytes(
    monkeypatch, tmp_path
):
    graph, captured_messages = _capturing_graph(monkeypatch, tmp_path)
    image = tmp_path / "thread-a" / "att_img" / "original.png"
    image.parent.mkdir(parents=True)
    image_bytes = b"image bytes"
    image.write_bytes(image_bytes)

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [HumanMessage(content="看图")],
                "pending_attachments": [
                    {
                        "attachment_id": "att_img",
                        "kind": "image",
                        "display_name": "diagram.png",
                        "mime_type": "image/png",
                        "storage_path": "thread-a/att_img/original.png",
                        "status": "ready",
                    }
                ],
            },
            {"configurable": {"thread_id": "thread-a"}},
        )
    )

    human_messages = [
        message for message in captured_messages[0] if isinstance(message, HumanMessage)
    ]
    image_blocks = [
        part
        for part in human_messages[-1].content
        if isinstance(part, dict) and part.get("type") == "image"
    ]
    assert image_blocks
    assert image_blocks[0]["mime_type"] == "image/png"
    assert "source_type" not in image_blocks[0]
    assert base64.b64decode(image_blocks[0]["base64"]) == image_bytes

    checkpoint_contents = "\n".join(str(message.content) for message in result["messages"])
    assert image_blocks[0]["base64"] not in checkpoint_contents
    assert image_bytes.decode("ascii") not in checkpoint_contents


def test_image_attachment_read_failure_does_not_leak_paths(tmp_path):
    from app.attachments.content_blocks import build_attachment_content_blocks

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


def test_missing_human_message_does_not_clear_pending(monkeypatch, tmp_path):
    graph, captured_messages = _capturing_graph(monkeypatch, tmp_path)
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

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [AIMessage(content="previous answer")],
                "pending_attachments": pending,
            },
            {"configurable": {"thread_id": "thread-a"}},
        )
    )

    assert not [
        message for message in captured_messages[0] if isinstance(message, HumanMessage)
    ]
    assert result["pending_attachments"] == pending


def test_attachment_read_failure_does_not_leak_paths(tmp_path):
    from app.attachments.content_blocks import build_attachment_content_blocks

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
