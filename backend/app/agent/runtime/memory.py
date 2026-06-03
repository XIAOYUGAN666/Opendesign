from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from langchain_core.messages import AnyMessage
from langgraph.runtime import Runtime

from app.agent.messages import latest_user_text, message_text

_MEMORY_NAMESPACE_PREFIX = ("opendesign", "memories")
_MEMORY_TYPES = {"user", "feedback", "project", "reference"}
_MAX_LOADED_MEMORIES = 5
_CJK_RELEVANCE_TERMS = (
    "缩进",
    "单引号",
    "双引号",
    "确认",
    "偏好",
    "项目",
    "来源",
    "工具",
    "修改",
)


def runtime_user_id(runtime: Runtime[Any]) -> str:
    context = runtime.context
    if isinstance(context, dict):
        return str(context.get("user_id") or "local-user")
    return str(getattr(context, "user_id", "local-user") or "local-user")


def _memory_namespace(runtime: Runtime[Any]) -> tuple[str, ...]:
    return (*_MEMORY_NAMESPACE_PREFIX, runtime_user_id(runtime))


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _record_from_store_value(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    name = str(value.get("name") or "").strip()
    mem_type = str(value.get("type") or "").strip()
    description = str(value.get("description") or "").strip()
    body = str(value.get("body") or "").strip()
    if not name or mem_type not in _MEMORY_TYPES or not description or not body:
        return None
    return {
        "name": name,
        "type": mem_type,
        "description": description,
        "body": body,
        "created_at": str(value.get("created_at") or ""),
        "updated_at": str(value.get("updated_at") or ""),
        "source_thread_id": str(value.get("source_thread_id") or ""),
    }


async def _list_memory_records(runtime: Runtime[Any]) -> list[dict[str, Any]]:
    if runtime.store is None:
        return []
    items = await runtime.store.asearch(_memory_namespace(runtime), limit=100)
    if not items:
        return []

    records: list[dict[str, Any]] = []
    for item in items:
        record = _record_from_store_value(getattr(item, "value", None))
        if record is not None:
            record["_key"] = str(getattr(item, "key", record["name"]))
            records.append(record)
    return records


def _query_terms(query: str) -> set[str]:
    lowered = query.lower()
    terms = {
        token
        for token in re.findall(r"[a-z0-9_+-]{3,}", lowered)
        if token not in {"the", "and", "for", "with"}
    }
    terms.update(term.lower() for term in _CJK_RELEVANCE_TERMS if term in query)
    return terms


def _memory_score(record: dict[str, Any], query: str) -> int:
    terms = _query_terms(query)
    if not terms:
        return 1

    haystack = " ".join(
        str(record.get(field) or "")
        for field in ("name", "type", "description", "body")
    ).lower()
    score = 0
    for term in terms:
        if term in haystack:
            score += 3 if any("\u4e00" <= char <= "\u9fff" for char in term) else 2
    return score


def _select_relevant_records(
    records: Sequence[dict[str, Any]],
    messages: Sequence[AnyMessage] | None,
) -> list[dict[str, Any]]:
    query = latest_user_text(messages or [])
    ranked = [
        (index, _memory_score(record, query), record)
        for index, record in enumerate(records)
    ]
    if query.strip():
        ranked = [item for item in ranked if item[1] > 0]
    ranked.sort(key=lambda item: (-item[1], item[0]))
    return [record for _, _, record in ranked[:_MAX_LOADED_MEMORIES]]


def _format_memory_context(records: Sequence[dict[str, Any]]) -> str:
    if not records:
        return ""

    lines: list[str] = []
    for record in records:
        lines.append(
            f"- [{record['type']}] {record['name']}: {record['description']}"
        )
        lines.append(f"  {record['body'][:1000]}")
    return "\n".join(lines)


async def load_long_term_memory(
    runtime: Runtime[Any],
    *,
    messages: Sequence[AnyMessage] | None = None,
) -> str:
    records = await _list_memory_records(runtime)
    selected = _select_relevant_records(records, messages)
    return _format_memory_context(selected)


def _memory_type_priority(record: dict[str, Any]) -> int:
    return {
        "user": 0,
        "feedback": 1,
        "project": 2,
        "reference": 3,
    }.get(str(record.get("type") or ""), 99)


def _memory_timestamp(record: dict[str, Any]) -> float:
    raw = str(record.get("updated_at") or record.get("created_at") or "").strip()
    if not raw:
        return 0.0
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


async def consolidate_long_term_memory(
    runtime: Runtime[Any],
    *,
    max_records: int = 30,
) -> int:
    if runtime.store is None:
        return 0

    records = await _list_memory_records(runtime)
    max_records = max(1, int(max_records))
    if len(records) <= max_records:
        return 0

    ranked = sorted(
        records,
        key=lambda record: (_memory_type_priority(record), -_memory_timestamp(record)),
    )
    keep_keys = {str(record.get("_key") or record["name"]) for record in ranked[:max_records]}
    namespace = _memory_namespace(runtime)
    deleted = 0
    for record in records:
        key = str(record.get("_key") or record["name"])
        if key in keep_keys:
            continue
        await runtime.store.adelete(namespace, key)
        deleted += 1
    return deleted


def _thread_id(runtime: Runtime[Any]) -> str:
    execution_info = getattr(runtime, "execution_info", None)
    return str(getattr(execution_info, "thread_id", "unknown-thread") or "unknown-thread")


def _build_record(
    *,
    name: str,
    mem_type: str,
    description: str,
    body: str,
    runtime: Runtime[Any],
) -> dict[str, Any]:
    now = _utc_now()
    return {
        "name": name,
        "type": mem_type,
        "description": description,
        "body": body,
        "created_at": now,
        "updated_at": now,
        "source_thread_id": _thread_id(runtime),
    }


def _has_memory_trigger(text: str) -> bool:
    lowered = text.lower()
    return any(
        marker in lowered
        for marker in (
            "记住",
            "remember",
            "以后",
            "偏好",
            "prefer",
            "preference",
        )
    )


def _extract_memory_records(user_text: str, runtime: Runtime[Any]) -> list[dict[str, Any]]:
    if not _has_memory_trigger(user_text):
        return []

    lowered = user_text.lower()
    records: list[dict[str, Any]] = []
    if "单引号" in user_text or "single quote" in lowered:
        records.append(
            _build_record(
                name="user-preference-python-single-quotes",
                mem_type="user",
                description="用户偏好用单引号写 Python 字符串",
                body=(
                    "用户表达了对字符串引号风格的稳定偏好："
                    f"{user_text.strip()}"
                ),
                runtime=runtime,
            )
        )
    if (
        "tab" in lowered
        or "tabs" in lowered
        or "制表符" in user_text
        or ("缩进" in user_text and "空格" in user_text)
    ):
        records.append(
            _build_record(
                name="user-preference-tabs-indentation",
                mem_type="user",
                description="用户偏好 tabs 缩进",
                body=f"用户表达了缩进风格偏好：{user_text.strip()}",
                runtime=runtime,
            )
        )
    if "确认" in user_text and ("rfem" in lowered or "修改" in user_text):
        records.append(
            _build_record(
                name="feedback-rfem-confirm-before-change",
                mem_type="feedback",
                description="RFEM 修改前需要先确认",
                body=f"用户给出 RFEM 工具使用反馈：{user_text.strip()}",
                runtime=runtime,
            )
        )

    if records:
        return records

    cleaned = re.sub(r"^(请)?记住[:：]?", "", user_text.strip(), flags=re.IGNORECASE)
    if not cleaned:
        return []
    slug_words = re.findall(r"[a-z0-9]+", cleaned.lower())
    slug = "-".join(slug_words[:8]) or "user-memory"
    return [
        _build_record(
            name=f"user-memory-{slug}",
            mem_type="user",
            description=cleaned[:80],
            body=cleaned,
            runtime=runtime,
        )
    ]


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
    if getattr(response, "tool_calls", None):
        return

    namespace = _memory_namespace(runtime)
    records = _extract_memory_records(user_text, runtime)
    if not records:
        return
    for record in records:
        await runtime.store.aput(namespace, record["name"], record)
    await consolidate_long_term_memory(runtime)
