import asyncio
from types import SimpleNamespace

from langchain_core.messages import AIMessage, HumanMessage

from app.agent import graph as agent_graph
from app.agent import nodes as agent_nodes


def test_pending_attachment_is_projected_into_model_call(monkeypatch, tmp_path):
    captured_messages = []

    class CapturingRunnable:
        async def ainvoke(self, messages):
            captured_messages.append(messages)
            return AIMessage(content="saw attachment")

    def fake_bind_tools(model, tools):
        return CapturingRunnable()

    original = tmp_path / "thread-a" / "att_1" / "original"
    original.parent.mkdir(parents=True)
    original.write_text("attached text", encoding="utf-8")
    extracted = tmp_path / "thread-a" / "att_1" / "extracted.txt"
    extracted.write_text("attached text", encoding="utf-8")

    settings = SimpleNamespace(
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

    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([], settings=settings)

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


def test_context_size_ignores_non_text_content_blocks():
    from app.agent.context import estimate_messages_size

    message = HumanMessage(
        content=[
            {"type": "text", "text": "hello"},
            {"type": "image", "source_type": "base64", "data": "A" * 1000000},
        ]
    )

    assert estimate_messages_size([message]) == len("hello")
