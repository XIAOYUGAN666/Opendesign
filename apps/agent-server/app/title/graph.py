from __future__ import annotations

import re
from typing import Any, TypedDict

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_deepseek import ChatDeepSeek
from langgraph.graph import END, START, StateGraph

from app.settings import load_settings


TITLE_LIMIT = 60
FALLBACK_LIMIT = 40
TITLE_PROMPT = (
    "只返回一个简短会话标题，不要解释，不要加引号。"
    "标题必须保持用户语言，最多 60 个 Unicode 字符。"
)


class TitleState(TypedDict, total=False):
    messages: list[BaseMessage]
    title: str
    title_generated: bool


def normalize_title(raw: str, limit: int = TITLE_LIMIT) -> str:
    title = re.sub(r"\s+", " ", raw).strip()
    title = title.strip("\"'“”‘’").strip()
    if not title:
        return "New Chat"
    return title[:limit]


async def generate_title(model: Any, source: str) -> str:
    messages = [
        SystemMessage(content=TITLE_PROMPT),
        HumanMessage(content=f"用户首条消息：{source}"),
    ]
    for _ in range(2):
        try:
            response = await model.ainvoke(messages)
            title = normalize_title(str(response.content))
            if title:
                return title
        except Exception:
            continue
    return normalize_title(source, limit=FALLBACK_LIMIT)


async def make_title_graph(config: dict[str, Any] | None = None):
    settings = load_settings()
    model = ChatDeepSeek(
        model="deepseek-v4-flash",
        api_key=settings.deepseek_api_key,
        timeout=settings.model_timeout_seconds,
        max_retries=settings.model_max_retries,
    )

    async def title_node(state: TitleState) -> dict[str, object]:
        first_user = next(
            (str(message.content) for message in state.get("messages", []) if isinstance(message, HumanMessage)),
            "New Chat",
        )
        return {
            "title": await generate_title(model, first_user),
            "title_generated": True,
        }

    builder = StateGraph(TitleState)
    builder.add_node("generate_title", title_node)
    builder.add_edge(START, "generate_title")
    builder.add_edge("generate_title", END)
    return builder.compile()
