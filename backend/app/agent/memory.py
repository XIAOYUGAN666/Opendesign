from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from langchain_core.messages import AnyMessage
from langgraph.runtime import Runtime

from app.agent.messages import latest_user_text, message_text

_MEMORY_NAMESPACE_PREFIX = ("opendesign", "memories")


def runtime_user_id(runtime: Runtime[Any]) -> str:
    context = runtime.context
    if isinstance(context, dict):
        return str(context.get("user_id") or "local-user")
    return str(getattr(context, "user_id", "local-user") or "local-user")


async def load_long_term_memory(runtime: Runtime[Any]) -> str:
    if runtime.store is None:
        return ""
    namespace = (*_MEMORY_NAMESPACE_PREFIX, runtime_user_id(runtime))
    items = await runtime.store.asearch(namespace, limit=5)
    if not items:
        return ""

    lines: list[str] = []
    for item in items:
        value = item.value if isinstance(item.value, dict) else {}
        user = str(value.get("user") or "").strip()
        assistant = str(value.get("assistant") or "").strip()
        if user:
            lines.append(f"- 用户曾问: {user[:500]}")
        if assistant:
            lines.append(f"  回答摘要: {assistant[:500]}")
    return "\n".join(lines)


async def save_long_term_memory(
    runtime: Runtime[Any],
    *,
    messages: Sequence[AnyMessage],
    response: AnyMessage,
) -> None:
    if runtime.store is None:
        return

    user_text = latest_user_text(messages)
    assistant_text = message_text(response).strip()
    if not user_text or not assistant_text:
        return

    now = datetime.now(UTC).isoformat()
    thread_id = runtime.execution_info.thread_id if runtime.execution_info else "unknown-thread"
    namespace = (*_MEMORY_NAMESPACE_PREFIX, runtime_user_id(runtime))
    await runtime.store.aput(
        namespace,
        f"{thread_id}:{now}",
        {
            "thread_id": thread_id,
            "created_at": now,
            "user": user_text[:2000],
            "assistant": assistant_text[:2000],
        },
    )
