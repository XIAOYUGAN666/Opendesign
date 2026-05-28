from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any, Literal

from langchain_core.messages import AIMessage, AnyMessage, SystemMessage, ToolMessage

from app.agent.messages import latest_user_text, message_text
from app.agent.modeling import ainvoke_with_retry, build_model
from app.knowledge.tools import MAX_VECTOR_DISTANCE
from app.runtime.config import AppSettings

DLUBAL_RETRY_LIMIT = 2
DLUBAL_TOOL_NAME = "search_dlubal_knowledge"

_DLUBAL_TERMS = ("dlubal", "rfem", "rstab")
_STRUCTURAL_TERMS = (
    "结构",
    "荷载",
    "载荷",
    "组合",
    "杆件",
    "板",
    "面",
    "截面",
    "钢结构",
    "混凝土",
    "稳定",
    "屈曲",
    "模态",
    "内力",
    "位移",
    "支座",
    "有限元",
    "分析",
    "设计",
    "规范",
    "材料",
    "网格",
    "模型",
    "导入",
    "截面库",
    "结果",
    "result combination",
    "load combination",
    "member",
    "surface",
    "section",
    "material",
    "mesh",
    "model",
    "import",
    "results",
    "steel",
    "concrete",
    "buckling",
    "stability",
    "modal",
    "support",
    "finite element",
    "structural",
)


def is_dlubal_intent(messages: list[Any]) -> bool:
    text = latest_user_text(messages).lower()
    if not text:
        return False

    has_dlubal_term = any(term in text for term in _DLUBAL_TERMS)
    if has_dlubal_term:
        return True

    return False


def route_dlubal_entry(
    state: dict[str, Any],
) -> Literal["dlubal_generate_query", "agent"]:
    if not bool(state.get("dlubal_knowledge_enabled", False)):
        return "agent"
    if is_dlubal_intent(list(state.get("messages", []))):
        return "dlubal_generate_query"
    return "agent"


def build_dlubal_query(state: dict[str, Any]) -> str:
    return latest_user_text(state.get("messages", []))


def generate_dlubal_query(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "dlubal_rag_query": build_dlubal_query(state),
        "dlubal_rag_attempts": 0,
        "dlubal_rag_results": [],
        "dlubal_rag_status": None,
        "dlubal_rag_error": None,
    }


def request_dlubal_retrieval(state: dict[str, Any]) -> dict[str, Any]:
    attempts = int(state.get("dlubal_rag_attempts") or 0) + 1
    query = str(state.get("dlubal_rag_query") or build_dlubal_query(state)).strip()
    message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": DLUBAL_TOOL_NAME,
                "args": {"query": query, "k": 5},
                "id": f"dlubal_rag_{attempts}",
            }
        ],
    )
    return {"messages": [message], "dlubal_rag_attempts": attempts}


def _latest_dlubal_tool_message(messages: Sequence[Any]) -> Any | None:
    latest_dlubal_tool_call_id: str | None = None
    for message in reversed(messages):
        if not isinstance(message, AIMessage):
            continue
        for tool_call in reversed(getattr(message, "tool_calls", []) or []):
            if not isinstance(tool_call, dict):
                continue
            if tool_call.get("name") == DLUBAL_TOOL_NAME:
                tool_call_id = tool_call.get("id")
                if tool_call_id:
                    latest_dlubal_tool_call_id = str(tool_call_id)
                    break
        if latest_dlubal_tool_call_id:
            break

    if latest_dlubal_tool_call_id:
        for message in reversed(messages):
            if (
                isinstance(message, ToolMessage)
                and getattr(message, "tool_call_id", None) == latest_dlubal_tool_call_id
            ):
                return message
        return None

    for message in reversed(messages):
        if not isinstance(message, ToolMessage):
            continue
        if getattr(message, "name", None) == DLUBAL_TOOL_NAME:
            return message
    return None


def _usable_hits(payload: dict[str, Any]) -> list[dict[str, Any]]:
    hits = payload.get("hits")
    if not isinstance(hits, list):
        return []
    return [
        hit
        for hit in hits
        if isinstance(hit, dict)
        and str(hit.get("content") or "").strip()
        and str(hit.get("citation") or "").strip()
        and _hit_score_is_usable(hit.get("score"))
    ]


def _hit_score_is_usable(score: Any) -> bool:
    if score is None:
        return True
    try:
        return float(score) <= MAX_VECTOR_DISTANCE
    except (TypeError, ValueError):
        return True


def grade_dlubal_tool_payload(tool_message: Any) -> dict[str, Any]:
    try:
        payload = json.loads(message_text(tool_message))
    except json.JSONDecodeError as exc:
        return {
            "dlubal_rag_status": "error",
            "dlubal_rag_query": None,
            "dlubal_rag_results": [],
            "dlubal_rag_error": f"无法解析 Dlubal 检索结果: {exc}",
        }

    if not isinstance(payload, dict):
        return {
            "dlubal_rag_status": "error",
            "dlubal_rag_query": None,
            "dlubal_rag_results": [],
            "dlubal_rag_error": "Dlubal 检索结果格式无效",
        }

    raw_status = str(payload.get("status") or "error")
    query = payload.get("query")
    error = payload.get("error")

    if raw_status == "ready":
        hits = _usable_hits(payload)
        return {
            "dlubal_rag_status": "relevant" if hits else "irrelevant",
            "dlubal_rag_query": query,
            "dlubal_rag_results": hits,
            "dlubal_rag_error": error,
        }

    if raw_status in {"no_index", "no_hits", "error"}:
        return {
            "dlubal_rag_status": raw_status,
            "dlubal_rag_query": query,
            "dlubal_rag_results": [],
            "dlubal_rag_error": error,
        }

    return {
        "dlubal_rag_status": "error",
        "dlubal_rag_query": query,
        "dlubal_rag_results": [],
        "dlubal_rag_error": error or f"未知 Dlubal 检索状态: {raw_status}",
    }


def grade_dlubal_results(state: dict[str, Any]) -> dict[str, Any]:
    tool_message = _latest_dlubal_tool_message(state.get("messages", []))
    if tool_message is None:
        graded = {
            "dlubal_rag_status": "error",
            "dlubal_rag_query": state.get("dlubal_rag_query"),
            "dlubal_rag_results": [],
            "dlubal_rag_error": "未找到 Dlubal 检索工具结果",
        }
    else:
        graded = grade_dlubal_tool_payload(tool_message)
        if graded.get("dlubal_rag_query") is None:
            graded["dlubal_rag_query"] = state.get("dlubal_rag_query")

    graded["last_knowledge_results"] = graded.get("dlubal_rag_results", [])
    return graded


def route_after_dlubal_grade(
    state: dict[str, Any],
) -> Literal["dlubal_answer", "dlubal_rewrite_query", "dlubal_no_answer"]:
    if state.get("dlubal_rag_status") == "relevant":
        return "dlubal_answer"
    if (
        state.get("dlubal_rag_status") in {"irrelevant", "no_hits"}
        and int(state.get("dlubal_rag_attempts") or 0) < DLUBAL_RETRY_LIMIT
    ):
        return "dlubal_rewrite_query"
    return "dlubal_no_answer"


def rewrite_dlubal_query(state: dict[str, Any]) -> dict[str, Any]:
    query = str(state.get("dlubal_rag_query") or build_dlubal_query(state)).strip()
    suffix = "Dlubal RFEM RSTAB 官方文档 结构分析"
    return {
        "dlubal_rag_query": f"{query} {suffix}".strip(),
        "dlubal_rag_results": [],
        "dlubal_rag_status": None,
        "dlubal_rag_error": None,
    }


def build_dlubal_answer_node(settings: AppSettings):
    async def answer_dlubal(state: dict[str, Any]) -> dict[str, list[AnyMessage]]:
        question = build_dlubal_query(state)
        results = state.get("dlubal_rag_results") or []
        evidence = "\n\n".join(
            f"[{index}] {hit.get('content', '')}\n引用: {hit.get('citation', '')}"
            for index, hit in enumerate(results, start=1)
            if isinstance(hit, dict)
        )
        messages: list[AnyMessage] = [
            SystemMessage(
                content=(
                    "你是 Dlubal RFEM/RSTAB 知识库问答助手。"
                    "只根据给定证据回答，并在答案中标注引用；证据不足时说明不会编造。"
                )
            ),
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
                content=f"根据当前 Dlubal 知识库证据回答：\n\n{question}\n\n{evidence}"
            )
        return {"messages": [response]}

    return answer_dlubal


def generate_dlubal_no_answer(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "messages": [
            AIMessage(
                content=(
                    "当前 Dlubal 知识库的证据/索引不足，无法可靠回答这个 RFEM/RSTAB 问题；"
                    "我不会编造。请先确认知识库已完成索引，或提供更具体的手册章节、构件类型、"
                    "荷载/组合设置等上下文。"
                )
            )
        ]
    }


def find_dlubal_tool(tools: Sequence[Any]) -> Any | None:
    for tool in tools:
        if getattr(tool, "name", None) == DLUBAL_TOOL_NAME:
            return tool
    return None
