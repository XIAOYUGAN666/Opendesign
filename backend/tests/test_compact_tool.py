from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage, ToolMessage
from langgraph.types import Command

from app.agent.tools.compact import COMPACT_TOOL_NAME, compact_context


def test_compact_context_deletes_old_messages_and_records_summary():
    messages = [
        HumanMessage(content="Original goal: improve context handling.", id="h1"),
        ToolMessage(content="large output", name="read_file", tool_call_id="read-1", id="t1"),
        AIMessage(
            content="",
            id="ai-compact",
            tool_calls=[
                {
                    "name": COMPACT_TOOL_NAME,
                    "args": {"focus": "preserve current goal"},
                    "id": "compact-call-1",
                }
            ],
        ),
    ]

    command = compact_context(
        focus="preserve current goal",
        state={"messages": messages},
        tool_call_id="compact-call-1",
    )

    assert isinstance(command, Command)
    assert "preserve current goal" in command.update["context_summary"]
    assert "Original goal: improve context handling." in command.update["context_summary"]
    updates = command.update["messages"]
    assert [message.id for message in updates if isinstance(message, RemoveMessage)] == [
        "h1",
        "t1",
    ]
    assert isinstance(updates[-1], ToolMessage)
    assert updates[-1].name == COMPACT_TOOL_NAME
    assert updates[-1].tool_call_id == "compact-call-1"
    assert "Compacted" in updates[-1].content
