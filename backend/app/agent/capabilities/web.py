"""
网络搜索能力提供者模块。

提供工厂函数，基于当前的环境变量配置
来初始化网络搜索工具（例如 TavilySearch）。
"""

from __future__ import annotations

import os
from typing import Any


def build_web_search_tools() -> list[Any]:
    """
    基于当前环境变量初始化并构建网络搜索工具。

    如果未配置有效的 `TAVILY_API_KEY`，将静默失败并返回空列表，
    确保 Agent 核心启动流程不受外部非关键依赖缺失的阻塞。
    """
    api_key = os.getenv("TAVILY_API_KEY", "").strip()
    if not api_key or api_key == "YOUR_TAVILY_API_KEY":
        return []

    from langchain_tavily import TavilySearch

    return [
        TavilySearch(
            max_results=5,
            topic="general",
            include_answer=False,
            include_raw_content=False,
            search_depth="advanced",
        )
    ]
