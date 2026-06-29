from __future__ import annotations

import os
import re
from collections.abc import Mapping
from typing import Any, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_deepseek import ChatDeepSeek
from langgraph.graph import END, START, StateGraph


TITLE_LIMIT = 60
FALLBACK_LIMIT = 40
TITLE_MODEL_ID = "deepseek-v4-flash"
TITLE_MODEL_TEMPERATURE = 0.5
TITLE_MODEL_TIMEOUT = 60.0
TITLE_MODEL_MAX_RETRIES = 2
TITLE_PROMPT = (
    "根据用户首条问题和助手首条回答生成一个简短会话标题。"
    "只返回标题，不要解释，不要加引号。"
    "标题必须保持用户语言，最多 60 个 Unicode 字符。"
)
MessageLike = BaseMessage | Mapping[str, Any]


class TitleModelConfigError(RuntimeError):
    pass


class TitleState(TypedDict, total=False):
    messages: list[MessageLike]
    title: str
    title_generated: bool


def normalize_title(raw: str, limit: int = TITLE_LIMIT) -> str:
    title = re.sub(r"\s+", " ", raw).strip()
    title = title.strip("\"'“”‘’").strip()
    if not title:
        return "New Chat"
    return title[:limit]


def message_content(message: MessageLike) -> str:
    content: Any
    if isinstance(message, BaseMessage):
        content = message.content
    else:
        content = message.get("content")
        data = message.get("data")
        if content is None and isinstance(data, Mapping):
            content = data.get("content")
    return str(content or "").strip()


def message_role(message: MessageLike) -> str:
    if isinstance(message, HumanMessage):
        return "human"
    if isinstance(message, AIMessage):
        return "ai"
    if isinstance(message, BaseMessage):
        return str(message.type).lower()

    role = message.get("type") or message.get("role")
    data = message.get("data")
    if role is None and isinstance(data, Mapping):
        role = data.get("type") or data.get("role")

    normalized = str(role or "").lower()
    return {"user": "human", "assistant": "ai"}.get(normalized, normalized)


def extract_first_turn(messages: list[MessageLike]) -> tuple[str, str]:
    question = ""
    for message in messages:
        content = message_content(message)
        role = message_role(message)
        if not question:
            if role == "human" and content:
                question = content
            continue
        if role == "ai" and content:
            return question, content
    return question or "New Chat", ""


async def generate_title(model: Any, question: str, answer: str) -> str:
    if not answer.strip():
        return normalize_title(question, limit=FALLBACK_LIMIT)

    messages = [
        SystemMessage(content=TITLE_PROMPT),
        HumanMessage(content=f"用户首条问题：{question}\n助手首条回答：{answer}"),
    ]
    for _ in range(2):
        try:
            response = await model.ainvoke(messages)
            title = normalize_title(str(response.content))
            if title:
                return title
        except Exception:
            continue
    return normalize_title(question, limit=FALLBACK_LIMIT)


async def make_title_graph(config: dict[str, Any] | None = None):
    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise TitleModelConfigError("title graph requires DEEPSEEK_API_KEY")

    model = ChatDeepSeek(
        model=TITLE_MODEL_ID,
        api_key=api_key,
        temperature=TITLE_MODEL_TEMPERATURE,
        timeout=TITLE_MODEL_TIMEOUT,
        max_retries=TITLE_MODEL_MAX_RETRIES,
    )

    async def title_node(state: TitleState) -> dict[str, object]:
        question, answer = extract_first_turn(state.get("messages", []))
        return {
            "title": await generate_title(model, question, answer),
            "title_generated": True,
        }

    builder = StateGraph(TitleState)
    builder.add_node("generate_title", title_node)
    builder.add_edge(START, "generate_title")
    builder.add_edge("generate_title", END)
    return builder.compile()
