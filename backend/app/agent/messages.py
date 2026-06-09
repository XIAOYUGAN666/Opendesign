from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def message_text(message: Any) -> str:
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text") or item.get("content")
                if text:
                    parts.append(str(text))
            elif item is not None:
                parts.append(str(item))
        return "\n".join(parts)
    return str(content or "")


def latest_user_text(messages: Sequence[Any]) -> str:
    for message in reversed(messages):
        message_type = getattr(message, "type", "")
        role = getattr(message, "role", "")
        if message_type in {"human", "user"} or role in {"human", "user"}:
            return message_text(message).strip()
    return ""
