"""
协调器状态（State）定义模块。

定义了 `OpenDesignCoordinatorState`，继承自基础的 `DeepAgentState`，
用于在 LangGraph/Agent 的节点流转之间保存和传递特定于本系统的状态变量
（如 MCP 快照状态）。
"""

from __future__ import annotations

from deepagents import DeepAgentState


class OpenDesignCoordinatorState(DeepAgentState, total=False):
    mcp_snapshot: dict[str, object]
