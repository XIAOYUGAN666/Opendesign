from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal

from langchain_core.messages import AIMessage, AnyMessage, SystemMessage, ToolMessage

from app.agent.messages import latest_user_text, message_text
from app.agent.runtime.modeling import ainvoke_with_retry, build_model
from app.knowledge.runtime import (
    KnowledgeSourceDescriptor,
    KnowledgeSourceRegistry,
    parse_knowledge_tool_payload,
)
from app.runtime.config import AppSettings

KNOWLEDGE_RETRY_LIMIT = 2
DLUBAL_SOURCE_ID = "dlubal_rfem"
DLUBAL_TOOL_NAME = "search_dlubal_knowledge"

_DLUBAL_TERMS = ("dlubal", "rfem", "rstab")


def build_dlubal_knowledge_source(tool: Any) -> KnowledgeSourceDescriptor:
    return KnowledgeSourceDescriptor(
        id=DLUBAL_SOURCE_ID,
        name="Dlubal RFEM/RSTAB knowledge",
        description="Dlubal RFEM/RSTAB manuals, workflows, and cited local knowledge.",
        tool=tool,
        domain_terms=_DLUBAL_TERMS,
        requires_flag="dlubal_knowledge_enabled",
        retrieval_type="vector",
        answer_policy=(
            "Use only returned Dlubal/RFEM/RSTAB evidence. Cite PDF pages or URLs. "
            "If evidence is insufficient, say you cannot answer reliably."
        ),
        rewrite_suffix="Dlubal RFEM RSTAB 官方文档 结构分析",
    )


def build_default_knowledge_source_registry(
    *,
    tools: Sequence[Any],
) -> KnowledgeSourceRegistry:
    sources: list[KnowledgeSourceDescriptor] = []
    for tool in tools:
        if str(getattr(tool, "name", "") or "") == DLUBAL_TOOL_NAME:
            sources.append(build_dlubal_knowledge_source(tool))
    return KnowledgeSourceRegistry(sources)


def select_knowledge_sources(
    state: dict[str, Any],
    registry: KnowledgeSourceRegistry,
) -> dict[str, Any]:
    messages = list(state.get("messages", []))
    selected = registry.select_for_messages(messages=messages, state=state)
    source_ids = [source.id for source in selected]
    query = latest_user_text(messages)
    update: dict[str, Any] = {
        "knowledge_selected_source_ids": source_ids,
        "knowledge_query": query,
        "knowledge_attempts": 0,
        "knowledge_results": [],
        "knowledge_status": None,
        "knowledge_error": None,
    }
    return update


def route_after_knowledge_selection(
    state: dict[str, Any],
) -> Literal["knowledge_request_tool", "agent"]:
    if state.get("knowledge_selected_source_ids"):
        return "knowledge_request_tool"
    return "agent"


def request_knowledge_retrieval(
    state: dict[str, Any],
    registry: KnowledgeSourceRegistry,
) -> dict[str, Any]:
    source_ids = [str(item) for item in state.get("knowledge_selected_source_ids", [])]
    selected = registry.selected(source_ids)
    query = str(state.get("knowledge_query") or latest_user_text(state.get("messages", []))).strip()
    attempts = int(state.get("knowledge_attempts") or 0) + 1
    tool_calls = [
        {
            "name": str(getattr(source.tool, "name", "") or ""),
            "args": {"query": query, "k": source.default_k},
            "id": f"knowledge-{source.id}-{attempts}",
        }
        for source in selected
    ]
    update: dict[str, Any] = {
        "messages": [AIMessage(content="", tool_calls=tool_calls)],
        "knowledge_attempts": attempts,
    }
    return update


def grade_knowledge_results(
    state: dict[str, Any],
    registry: KnowledgeSourceRegistry,
) -> dict[str, Any]:
    source_ids = [str(item) for item in state.get("knowledge_selected_source_ids", [])]
    selected = registry.selected(source_ids)
    latest_tool_messages = _latest_tool_messages_by_source(state.get("messages", []), selected)

    all_hits: list[dict[str, Any]] = []
    statuses: list[str] = []
    errors: list[str] = []

    for source in selected:
        tool_message = latest_tool_messages.get(source.id)
        if tool_message is None:
            payload = {
                "status": "error",
                "query": state.get("knowledge_query"),
                "hits": [],
                "error": f"未找到知识源 {source.id} 的检索工具结果",
                "answer_policy": source.answer_policy,
            }
        else:
            payload = parse_knowledge_tool_payload(message_text(tool_message))
            if payload.get("answer_policy") is None:
                payload["answer_policy"] = source.answer_policy

        statuses.append(str(payload.get("status") or "error"))
        if payload.get("error"):
            errors.append(f"{source.id}: {payload['error']}")

        for hit in payload.get("hits") or []:
            if not isinstance(hit, dict):
                continue
            enriched = dict(hit)
            enriched["source_id"] = source.id
            enriched["source_name"] = source.name
            enriched["retrieval_type"] = source.retrieval_type
            enriched["answer_policy"] = payload.get("answer_policy") or source.answer_policy
            all_hits.append(enriched)

    status = _aggregate_status(statuses, all_hits)
    update: dict[str, Any] = {
        "knowledge_status": status,
        "knowledge_results": all_hits,
        "knowledge_error": "\n".join(errors) if errors else None,
        "last_knowledge_results": all_hits,
    }
    return update


def route_after_knowledge_grade(
    state: dict[str, Any],
) -> Literal["knowledge_answer", "knowledge_rewrite_query", "knowledge_no_answer"]:
    status = state.get("knowledge_status")
    if status == "relevant":
        return "knowledge_answer"
    if status in {"irrelevant", "no_hits"} and int(state.get("knowledge_attempts") or 0) < (
        KNOWLEDGE_RETRY_LIMIT
    ):
        return "knowledge_rewrite_query"
    return "knowledge_no_answer"


def rewrite_knowledge_query(
    state: dict[str, Any],
    registry: KnowledgeSourceRegistry,
) -> dict[str, Any]:
    source_ids = [str(item) for item in state.get("knowledge_selected_source_ids", [])]
    suffixes: list[str] = []
    for source in registry.selected(source_ids):
        suffix = source.rewrite_suffix.strip()
        if suffix and suffix not in suffixes:
            suffixes.append(suffix)
    query = str(state.get("knowledge_query") or latest_user_text(state.get("messages", []))).strip()
    rewritten = " ".join([query, *suffixes]).strip()
    update: dict[str, Any] = {
        "knowledge_query": rewritten,
        "knowledge_results": [],
        "knowledge_status": None,
        "knowledge_error": None,
    }
    return update


def build_knowledge_answer_node(
    settings: AppSettings,
    registry: KnowledgeSourceRegistry,
):
    async def answer_with_knowledge(state: dict[str, Any]) -> dict[str, list[AnyMessage]]:
        question = str(
            state.get("knowledge_query") or latest_user_text(state.get("messages", []))
        ).strip()
        results = state.get("knowledge_results") or []
        evidence = _format_evidence(results)
        source_ids = [str(item) for item in state.get("knowledge_selected_source_ids", [])]
        policies = "\n".join(
            f"- {source.id}: {source.answer_policy}" for source in registry.selected(source_ids)
        )
        messages: list[AnyMessage] = [
            SystemMessage(
                content=(
                    "你是 OpenDesign 知识编排回答节点。只根据给定证据回答，"
                    "在答案中标注引用；证据不足时明确说明不会编造。"
                )
            ),
            SystemMessage(content=f"知识源策略:\n{policies or '(no source policy)'}"),
            SystemMessage(content=f"检索证据:\n{evidence}"),
            *list(state.get("messages", [])),
        ]
        response = await ainvoke_with_retry(
            build_model(settings.default_model, settings),
            messages,
            settings,
        )
        if not message_text(response).strip():
            response = AIMessage(
                content=f"根据当前知识库证据回答：\n\n{question}\n\n{evidence}"
            )
        return {"messages": [response]}

    return answer_with_knowledge


def generate_knowledge_no_answer(state: dict[str, Any]) -> dict[str, Any]:
    source_ids = ", ".join(str(item) for item in state.get("knowledge_selected_source_ids", []))
    return {
        "messages": [
            AIMessage(
                content=(
                    "当前知识库证据/索引不足，无法可靠回答或指导这个任务；我不会编造。"
                    f"已查询知识源：{source_ids or '无'}。请先确认相关知识源已完成索引，"
                    "或提供更具体的软件、构件、规范、材料、荷载和操作上下文。"
                )
            )
        ]
    }


def _aggregate_status(statuses: Sequence[str], hits: Sequence[dict[str, Any]]) -> str:
    if hits:
        return "relevant"
    if not statuses:
        return "irrelevant"
    if any(status == "no_index" for status in statuses):
        return "no_index"
    if any(status == "error" for status in statuses):
        return "error"
    if any(status == "no_hits" for status in statuses):
        return "no_hits"
    return "irrelevant"


def _latest_tool_messages_by_source(
    messages: Sequence[Any],
    sources: Sequence[KnowledgeSourceDescriptor],
) -> dict[str, ToolMessage]:
    tool_to_source = {
        str(getattr(source.tool, "name", "") or ""): source.id for source in sources
    }
    latest_call_ids: dict[str, str] = {}

    for message in reversed(messages):
        if not isinstance(message, AIMessage):
            continue
        for tool_call in reversed(getattr(message, "tool_calls", []) or []):
            if not isinstance(tool_call, dict):
                continue
            source_id = tool_to_source.get(str(tool_call.get("name") or ""))
            tool_call_id = tool_call.get("id")
            if source_id and tool_call_id and source_id not in latest_call_ids:
                latest_call_ids[source_id] = str(tool_call_id)
        if len(latest_call_ids) == len(tool_to_source):
            break

    found: dict[str, ToolMessage] = {}
    for message in reversed(messages):
        if not isinstance(message, ToolMessage):
            continue
        for source_id, tool_call_id in latest_call_ids.items():
            if source_id in found:
                continue
            if getattr(message, "tool_call_id", None) == tool_call_id:
                found[source_id] = message
    return found


def _format_evidence(results: Sequence[Any]) -> str:
    lines: list[str] = []
    for index, hit in enumerate(results, start=1):
        if not isinstance(hit, dict):
            continue
        source = hit.get("source_name") or hit.get("source_id") or "knowledge"
        lines.append(
            f"[{index}] 来源: {source}\n"
            f"{hit.get('content', '')}\n"
            f"引用: {hit.get('citation', '')}"
        )
    return "\n\n".join(lines) if lines else "(no evidence)"
