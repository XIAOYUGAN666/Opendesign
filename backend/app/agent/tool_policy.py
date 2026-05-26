from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from langchain_core.tools import BaseTool, StructuredTool
from langgraph.types import interrupt

RiskLevel = Literal["read", "high"]

_RFEM_MARKERS = ("rfem", "rstab", "dlubal rfem")
_READ_MARKERS = ("get", "read", "list", "query", "inspect", "describe", "获取", "读取", "查询")
_HIGH_RISK_MARKERS = (
    "create",
    "set",
    "update",
    "modify",
    "delete",
    "remove",
    "calculate",
    "save",
    "export",
    "import",
    "add",
    "apply",
    "run",
    "新建",
    "修改",
    "删除",
    "计算",
    "保存",
    "导出",
)


@dataclass(slots=True)
class ToolPolicy:
    server: str
    tool_name: str
    risk_level: RiskLevel
    requires_confirmation: bool
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "server": self.server,
            "tool_name": self.tool_name,
            "risk_level": self.risk_level,
            "requires_confirmation": self.requires_confirmation,
            "enabled": self.enabled,
        }


def _tool_text(tool: BaseTool) -> str:
    return f"{getattr(tool, 'name', '')} {getattr(tool, 'description', '')}".lower()


def is_rfem_tool(tool: BaseTool) -> bool:
    name = str(getattr(tool, "name", "") or "").lower()
    if name == "search_dlubal_knowledge":
        return False
    text = _tool_text(tool)
    return any(marker in text for marker in _RFEM_MARKERS)


def classify_tool_risk(tool: BaseTool) -> ToolPolicy:
    text = _tool_text(tool)
    high_risk = any(marker in text for marker in _HIGH_RISK_MARKERS)
    read_like = any(marker in text for marker in _READ_MARKERS)
    risk_level: RiskLevel = "high" if high_risk or not read_like else "read"
    return ToolPolicy(
        server="rfem",
        tool_name=str(getattr(tool, "name", "") or ""),
        risk_level=risk_level,
        requires_confirmation=risk_level == "high",
    )


def wrap_rfem_tool_for_approval(tool: BaseTool) -> BaseTool:
    if not is_rfem_tool(tool):
        return tool

    policy = classify_tool_risk(tool)
    if not policy.requires_confirmation:
        return tool

    async def guarded_tool(**kwargs: Any) -> Any:
        decision = interrupt(
            {
                "kind": "rfem_tool_approval",
                "tool_name": tool.name,
                "risk_level": policy.risk_level,
                "args": kwargs,
                "message": "RFEM 高风险工具调用需要用户确认。",
                "allowed_decisions": ["approve", "edit", "reject"],
            }
        )
        if isinstance(decision, dict) and decision.get("type") == "reject":
            return "用户已拒绝执行 RFEM 工具调用。"

        next_args = kwargs
        if isinstance(decision, dict) and decision.get("type") == "edit":
            edited_args = decision.get("args")
            if isinstance(edited_args, dict):
                next_args = edited_args

        return await tool.ainvoke(next_args)

    return StructuredTool.from_function(
        coroutine=guarded_tool,
        name=tool.name,
        description=f"{tool.description}\n\nOpenDesign: high-risk RFEM action; requires approval.",
        args_schema=tool.args_schema,
    )
