from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from langchain_core.messages import AnyMessage, HumanMessage, ToolMessage


@dataclass(frozen=True, slots=True)
class ContextCompactionPolicy:
    max_messages: int = 50
    keep_head_messages: int = 3
    tool_result_budget_chars: int = 200_000
    large_tool_result_threshold_chars: int = 30_000
    persisted_preview_chars: int = 2_000
    keep_recent_tool_results: int = 3
    compact_tool_result_min_chars: int = 120
    reactive_tail_messages: int = 5
    max_reactive_compactions: int = 1
    auto_compact_chars: int = 120_000
    tool_results_dir: Path | None = None
    transcript_dir: Path | None = None


def context_policy_from_settings(settings: Any) -> ContextCompactionPolicy:
    raw_policy = getattr(settings, "context_policy", {}) or {}
    if not isinstance(raw_policy, dict):
        raw_policy = {}

    tool_results_dir = raw_policy.get("tool_results_dir")
    if tool_results_dir is not None:
        tool_results_dir = Path(tool_results_dir)
    transcript_dir = raw_policy.get("transcript_dir")
    if transcript_dir is not None:
        transcript_dir = Path(transcript_dir)

    return ContextCompactionPolicy(
        max_messages=int(raw_policy.get("max_messages", 50)),
        keep_head_messages=int(raw_policy.get("keep_head_messages", 3)),
        tool_result_budget_chars=int(raw_policy.get("tool_result_budget_chars", 200_000)),
        large_tool_result_threshold_chars=int(
            raw_policy.get("large_tool_result_threshold_chars", 30_000)
        ),
        persisted_preview_chars=int(raw_policy.get("persisted_preview_chars", 2_000)),
        keep_recent_tool_results=int(raw_policy.get("keep_recent_tool_results", 3)),
        compact_tool_result_min_chars=int(
            raw_policy.get("compact_tool_result_min_chars", 120)
        ),
        reactive_tail_messages=int(raw_policy.get("reactive_tail_messages", 5)),
        max_reactive_compactions=int(raw_policy.get("max_reactive_compactions", 1)),
        auto_compact_chars=int(raw_policy.get("auto_compact_chars", 120_000)),
        tool_results_dir=tool_results_dir,
        transcript_dir=transcript_dir,
    )


def _content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, dict):
                part_type = part.get("type")
                if part_type is not None and part_type != "text":
                    continue
                text = part.get("text") or part.get("content")
                if isinstance(text, str):
                    parts.append(text)
            elif isinstance(part, str):
                parts.append(part)
        return "\n".join(parts)
    return str(content or "")


def _content_size(message: AnyMessage) -> int:
    return len(_content_text(getattr(message, "content", "")))


def estimate_messages_size(messages: list[AnyMessage]) -> int:
    return sum(_content_size(message) for message in messages)


def _persist_tool_result(message: ToolMessage, policy: ContextCompactionPolicy) -> str:
    output = _content_text(message.content)
    tool_results_dir = policy.tool_results_dir or Path(".task_outputs") / "tool-results"
    tool_results_dir.mkdir(parents=True, exist_ok=True)
    path = tool_results_dir / f"{message.tool_call_id or 'unknown'}.txt"
    if not path.exists():
        path.write_text(output, encoding="utf-8")
    preview = output[: policy.persisted_preview_chars]
    return (
        "<persisted-output>\n"
        f"Full output: {path}\n"
        f"Preview:\n{preview}\n"
        "</persisted-output>"
    )


def tool_result_budget(
    messages: list[AnyMessage],
    policy: ContextCompactionPolicy,
) -> list[AnyMessage]:
    tool_messages = [message for message in messages if isinstance(message, ToolMessage)]
    total = sum(_content_size(message) for message in tool_messages)
    if total <= policy.tool_result_budget_chars:
        return list(messages)

    compacted = list(messages)
    ranked = sorted(
        enumerate(compacted),
        key=lambda item: _content_size(item[1]),
        reverse=True,
    )
    for index, message in ranked:
        if total <= policy.tool_result_budget_chars:
            break
        if not isinstance(message, ToolMessage):
            continue
        content = _content_text(message.content)
        if len(content) <= policy.large_tool_result_threshold_chars:
            continue
        replacement = _persist_tool_result(message, policy)
        compacted[index] = message.model_copy(update={"content": replacement})
        total = total - len(content) + len(replacement)
    return compacted


def micro_compact_tool_results(
    messages: list[AnyMessage],
    policy: ContextCompactionPolicy,
) -> list[AnyMessage]:
    tool_indexes = [
        index for index, message in enumerate(messages) if isinstance(message, ToolMessage)
    ]
    if len(tool_indexes) <= policy.keep_recent_tool_results:
        return list(messages)

    compacted = list(messages)
    old_indexes = tool_indexes[: -policy.keep_recent_tool_results]
    for index in old_indexes:
        message = compacted[index]
        content = _content_text(message.content)
        if len(content) < policy.compact_tool_result_min_chars:
            continue
        compacted[index] = message.model_copy(
            update={"content": "[Earlier tool result compacted. Re-run if needed.]"}
        )
    return compacted


def snip_compact_messages(
    messages: list[AnyMessage],
    policy: ContextCompactionPolicy,
) -> list[AnyMessage]:
    if len(messages) <= policy.max_messages:
        return list(messages)

    keep_head = max(0, policy.keep_head_messages)
    keep_tail = max(0, policy.max_messages - keep_head)
    snipped = len(messages) - keep_head - keep_tail
    if snipped <= 0:
        return list(messages)

    boundary = HumanMessage(
        content=f"[snipped {snipped} messages from conversation middle]"
    )
    return [*messages[:keep_head], boundary, *messages[-keep_tail:]]


def compact_messages_for_model(
    messages: list[AnyMessage],
    policy: ContextCompactionPolicy,
) -> list[AnyMessage]:
    compacted = tool_result_budget(messages, policy)
    compacted = snip_compact_messages(compacted, policy)
    compacted = micro_compact_tool_results(compacted, policy)
    compacted = auto_compact_messages(compacted, policy)
    return compacted


def summarize_messages_for_compaction(
    messages: list[AnyMessage],
    *,
    focus: str = "",
) -> str:
    lines = ["[Compacted context summary]"]
    if focus.strip():
        lines.append(f"Focus: {focus.strip()}")

    for message in messages:
        text = _content_text(getattr(message, "content", "")).strip()
        if not text:
            continue
        label = getattr(message, "type", "message")
        if isinstance(message, ToolMessage):
            label = f"tool:{message.name or 'unknown'}"
        lines.append(f"- {label}: {text[:500]}")

    return "\n".join(lines)


def reactive_compact_messages(
    messages: list[AnyMessage],
    policy: ContextCompactionPolicy,
) -> list[AnyMessage]:
    summary = summarize_messages_for_compaction(messages)
    tail_count = max(0, policy.reactive_tail_messages)
    tail = messages[-tail_count:] if tail_count else []
    return [
        HumanMessage(content=f"[Reactive compact]\n\n{summary}"),
        *tail,
    ]


def write_transcript(
    messages: list[AnyMessage],
    policy: ContextCompactionPolicy,
) -> Path | None:
    transcript_dir = policy.transcript_dir
    if transcript_dir is None:
        return None
    transcript_dir.mkdir(parents=True, exist_ok=True)
    path = transcript_dir / f"transcript_{time.time_ns()}.jsonl"
    with path.open("w", encoding="utf-8") as file:
        for message in messages:
            if hasattr(message, "model_dump"):
                payload = message.model_dump()
            else:
                payload = {
                    "type": getattr(message, "type", "message"),
                    "content": getattr(message, "content", ""),
                }
            file.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")
    return path


def auto_compact_messages(
    messages: list[AnyMessage],
    policy: ContextCompactionPolicy,
) -> list[AnyMessage]:
    if estimate_messages_size(messages) <= policy.auto_compact_chars:
        return list(messages)
    write_transcript(messages, policy)
    summary = summarize_messages_for_compaction(messages)
    return [HumanMessage(content=f"[Auto compact]\n\n{summary}")]


def is_context_length_error(exc: Exception) -> bool:
    text = str(exc).lower()
    return any(
        marker in text
        for marker in (
            "prompt_too_long",
            "too many tokens",
            "context length",
            "context_length_exceeded",
        )
    )
