from langchain_core.messages import AIMessage, ToolMessage

from app.agent.params.middleware.tool_result_budget import project_tool_results


def test_parallel_tool_outputs_keep_utf8_head_tail_with_independent_limits():
    messages = [
        ToolMessage("甲" * 20 + "中间" * 30 + "乙" * 20, tool_call_id="a", name="mcp"),
        ToolMessage("🐈" * 20 + "middle" * 30 + "🪵" * 20, tool_call_id="b", name="other"),
    ]

    first, second = project_tool_results(messages, max_tokens=10)

    assert first.content.startswith("甲" * 6) and first.content.endswith("乙" * 6)
    assert second.content.startswith("🐈" * 5) and second.content.endswith("🪵" * 5)
    assert "tokens truncated" in first.content and "中间" not in first.content
    assert "tokens truncated" in second.content and "middle" not in second.content
    assert first.tool_call_id == "a" and second.tool_call_id == "b"
    assert "中间" in messages[0].content and "middle" in messages[1].content


def test_fetch_truncates_model_text_and_keeps_source_artifact():
    title = "### 文档\nhttps://example.org/\n\n"
    body = "甲" * 80 + "中间" * 100 + "乙" * 80
    message = ToolMessage(
        title + body,
        tool_call_id="fetch",
        name="web_fetch",
        artifact={"result": {"url": "https://example.org/", "content": body}},
    )

    [projected] = project_tool_results([message], max_tokens=40)

    assert projected.content.startswith(title)
    assert projected.content.endswith("乙" * 26)
    assert "tokens truncated" in projected.content
    assert "result_ref" not in projected.content and "next_position" not in projected.content
    assert projected.artifact == message.artifact
    assert message.content == title + body


def test_knowledge_delivery_media_and_errors_keep_their_contract():
    dispatch = AIMessage(
        content="",
        tool_calls=[
            {
                "id": name,
                "name": "task",
                "args": {"subagent_type": subagent},
            }
            for name, subagent in [("knowledge", "knowledge-researcher"), ("general", "general-purpose")]
        ],
    )
    knowledge = ToolMessage(
        '{"kind":"knowledge_delivery","items":[],"citations":[]}',
        name="task",
        tool_call_id="knowledge",
    )
    general = ToolMessage("text" * 200, name="task", tool_call_id="general")
    visual = ToolMessage(
        [
            {"type": "text", "text": "Authorized knowledge evidence"},
            {"type": "image", "base64": "dGVzdA==" * 300, "mime_type": "image/png"},
        ],
        name="read_visual",
        tool_call_id="visual",
    )
    failure = ToolMessage("failure" * 50, name="web_fetch", tool_call_id="error", status="error")
    short = ToolMessage("short", name="search", tool_call_id="short")

    result = project_tool_results([dispatch, knowledge, general, visual, failure, short], max_tokens=5)

    assert all(
        result[index] is message
        for index, message in [(0, dispatch), (1, knowledge), (3, visual), (4, failure), (5, short)]
    )
    assert "tokens truncated" in result[2].content


def test_text_blocks_share_a_single_limit_and_keep_the_result_ends():
    message = ToolMessage(
        [{"type": "text", "text": value} for value in ["head" * 30, "skipped", "tail" * 30]],
        name="mcp",
        tool_call_id="blocks",
    )

    [projected] = project_tool_results([message], max_tokens=10)

    [block] = projected.content
    assert block["type"] == "text"
    assert block["text"].startswith("head" * 5)
    assert block["text"].endswith("tail" * 5)
    assert "tokens truncated" in block["text"] and "skipped" not in block["text"]
