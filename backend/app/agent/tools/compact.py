from __future__ import annotations

from typing import Annotated, Any

from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage, ToolMessage
from langchain_core.tools import InjectedToolCallId, StructuredTool
from langgraph.prebuilt import InjectedState
from langgraph.types import Command

from app.agent.messages import message_text

COMPACT_TOOL_NAME = "compact"


def summarize_messages_for_compaction(
    messages: list[Any],
    *,
    focus: str = "",
) -> str:
    lines = ["[Compacted context summary]"]
    if focus.strip():
        lines.append(f"Focus: {focus.strip()}")

    for message in messages:
        if isinstance(message, AIMessage) and getattr(message, "tool_calls", None):
            continue
        text = message_text(message).strip()
        if not text:
            continue
        if isinstance(message, HumanMessage):
            label = "User"
        elif isinstance(message, ToolMessage):
            label = f"Tool {message.name or 'unknown'}"
        elif isinstance(message, AIMessage):
            label = "Assistant"
        else:
            label = getattr(message, "type", "Message")
        lines.append(f"- {label}: {text[:500]}")

    return "\n".join(lines)


def compact_context(
    *,
    focus: str = "",
    state: dict[str, Any],
    tool_call_id: str,
) -> Command:
    """Compact prior messages while preserving the active compact tool-call pair."""

    messages = list(state.get("messages", []))
    summary = summarize_messages_for_compaction(messages, focus=focus)
    messages_to_remove = messages[:-1] if messages else []
    updates: list[Any] = [
        RemoveMessage(id=message.id)
        for message in messages_to_remove
        if getattr(message, "id", None)
    ]
    updates.append(
        ToolMessage(
            content="[Compacted. Conversation history has been summarized.]",
            name=COMPACT_TOOL_NAME,
            tool_call_id=tool_call_id,
        )
    )
    return Command(
        update={
            "context_summary": summary,
            "messages": updates,
        }
    )


def build_compact_tool() -> StructuredTool:
    def compact(
        focus: str = "",
        state: Annotated[dict[str, Any], InjectedState] = None,
        tool_call_id: Annotated[str, InjectedToolCallId] = "",
    ) -> Command:
        """Summarize earlier conversation to free active context space."""

        return compact_context(
            focus=focus,
            state=state or {},
            tool_call_id=tool_call_id,
        )

    return StructuredTool.from_function(
        func=compact,
        name=COMPACT_TOOL_NAME,
        description=(
            "Summarize earlier conversation and remove old messages from active "
            "context when the thread is getting long or the user asks to compact."
        ),
    )
