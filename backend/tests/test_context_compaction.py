from __future__ import annotations

from langchain_core.messages import HumanMessage, ToolMessage

from app.agent.context import (
    ContextCompactionPolicy,
    auto_compact_messages,
    micro_compact_tool_results,
    snip_compact_messages,
    tool_result_budget,
)


def test_tool_result_budget_persists_large_tool_messages(tmp_path):
    policy = ContextCompactionPolicy(
        tool_result_budget_chars=40,
        large_tool_result_threshold_chars=20,
        persisted_preview_chars=8,
        tool_results_dir=tmp_path / "tool-results",
    )
    large_content = "A" * 60
    messages = [
        ToolMessage(
            content=large_content,
            name="read_file",
            tool_call_id="tool-call-1",
        ),
        ToolMessage(
            content="small",
            name="glob",
            tool_call_id="tool-call-2",
        ),
    ]

    compacted = tool_result_budget(messages, policy)

    assert compacted[0].content.startswith("<persisted-output>")
    assert "tool-call-1.txt" in compacted[0].content
    assert "Preview:\nAAAAAAAA" in compacted[0].content
    assert compacted[1].content == "small"
    assert (tmp_path / "tool-results" / "tool-call-1.txt").read_text(
        encoding="utf-8"
    ) == large_content


def test_micro_compact_replaces_old_tool_results_with_placeholders():
    policy = ContextCompactionPolicy(
        keep_recent_tool_results=2,
        compact_tool_result_min_chars=10,
    )
    messages = [
        ToolMessage(content="old-result-" + "A" * 20, name="read", tool_call_id="1"),
        ToolMessage(content="middle-result-" + "B" * 20, name="read", tool_call_id="2"),
        ToolMessage(content="recent-result-" + "C" * 20, name="read", tool_call_id="3"),
    ]

    compacted = micro_compact_tool_results(messages, policy)

    assert compacted[0].content == "[Earlier tool result compacted. Re-run if needed.]"
    assert compacted[1].content == "middle-result-" + "B" * 20
    assert compacted[2].content == "recent-result-" + "C" * 20


def test_snip_compact_keeps_head_and_tail_with_boundary_message():
    policy = ContextCompactionPolicy(max_messages=5, keep_head_messages=1)
    messages = [HumanMessage(content=f"message-{index}") for index in range(7)]

    compacted = snip_compact_messages(messages, policy)

    assert [message.content for message in compacted] == [
        "message-0",
        "[snipped 2 messages from conversation middle]",
        "message-3",
        "message-4",
        "message-5",
        "message-6",
    ]


def test_auto_compact_writes_transcript_and_replaces_history(tmp_path):
    policy = ContextCompactionPolicy(
        auto_compact_chars=10,
        transcript_dir=tmp_path / "transcripts",
    )
    messages = [
        HumanMessage(content="old context"),
        HumanMessage(content="important latest request"),
    ]

    compacted = auto_compact_messages(messages, policy)

    assert len(compacted) == 1
    assert compacted[0].content.startswith("[Auto compact]")
    assert "old context" in compacted[0].content
    assert "important latest request" in compacted[0].content
    transcripts = list((tmp_path / "transcripts").glob("transcript_*.jsonl"))
    assert len(transcripts) == 1
    transcript_text = transcripts[0].read_text(encoding="utf-8")
    assert "old context" in transcript_text
    assert "important latest request" in transcript_text
