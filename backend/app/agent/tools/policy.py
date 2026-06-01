from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool
from langgraph.types import interrupt

from app.agent.tools.hooks import ToolHookContext, ToolHookResult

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


AuditStoreFactory = Callable[[], Any]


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


class PermissionPolicy:
    def __init__(
        self,
        *,
        audit_store_factory: AuditStoreFactory | None = None,
        allowed_decisions: Sequence[str] = ("approve", "edit", "reject"),
    ) -> None:
        self.audit_store_factory = audit_store_factory
        self.allowed_decisions = tuple(allowed_decisions)

    def should_interrupt(self, policy: ToolPolicy) -> bool:
        return policy.enabled and policy.requires_confirmation

    async def pre_tool_use(self, context: ToolHookContext) -> ToolHookResult | None:
        policy = self.policy_from_context(context)
        if not self.should_interrupt(policy):
            return None

        decision = interrupt(self.build_interrupt_payload(policy, context.args))
        normalized = self.normalize_decision(decision, policy.tool_name)

        if normalized["type"] == "reject":
            await self.audit_decision(
                policy,
                "reject",
                context.args,
                config=context.config,
            )
            return ToolHookResult(
                block_message=self.rejection_message(policy, normalized.get("message"))
            )

        next_args = context.args
        if normalized["type"] == "edit" and isinstance(normalized.get("args"), dict):
            next_args = normalized["args"]

        await self.audit_decision(
            policy,
            normalized["type"],
            next_args,
            config=context.config,
        )
        if normalized["type"] == "edit":
            return ToolHookResult(updated_args=next_args)
        return None

    def policy_from_context(self, context: ToolHookContext) -> ToolPolicy:
        risk_level: RiskLevel = "read" if context.risk_level == "read" else "high"
        return ToolPolicy(
            server=context.group or "",
            tool_name=context.tool_name,
            risk_level=risk_level,
            requires_confirmation=context.requires_confirmation,
        )

    def build_interrupt_payload(
        self,
        policy: ToolPolicy,
        args: dict[str, Any],
    ) -> dict[str, Any]:
        server_label = policy.server.upper() if policy.server else "Tool"
        return {
            "kind": f"{policy.server}_tool_approval" if policy.server else "tool_approval",
            "server": policy.server,
            "tool_name": policy.tool_name,
            "risk_level": policy.risk_level,
            "args": args,
            "message": f"{server_label} 高风险工具调用需要用户确认。",
            "allowed_decisions": list(self.allowed_decisions),
        }

    def normalize_decision(
        self,
        decision: Any,
        tool_name: str,
    ) -> dict[str, Any]:
        if isinstance(decision, bool):
            return {"type": "approve" if decision else "reject"}
        if not isinstance(decision, dict):
            return {"type": "approve"}

        decision_body = decision
        decisions = decision.get("decisions")
        if isinstance(decisions, list) and decisions and isinstance(decisions[0], dict):
            decision_body = decisions[0]

        decision_type = (
            decision_body.get("type")
            or decision_body.get("decision")
            or decision_body.get("action")
        )
        if decision_type not in self.allowed_decisions:
            return {
                "type": "reject",
                "message": f"Unsupported approval decision: {decision_type}",
            }

        edited_action = decision_body.get("edited_action")
        if decision_type == "edit" and isinstance(edited_action, dict):
            edited_name = edited_action.get("name")
            if edited_name and edited_name != tool_name:
                return {
                    "type": "reject",
                    "message": "Edited action changed the tool name.",
                }
            return {"type": "edit", "args": edited_action.get("args")}

        return {
            "type": decision_type,
            "args": decision_body.get("args"),
            "message": decision_body.get("message") or decision_body.get("reason"),
        }

    async def audit_decision(
        self,
        policy: ToolPolicy,
        decision: str,
        args: dict[str, Any],
        *,
        config: RunnableConfig | None = None,
    ) -> None:
        if self.audit_store_factory is None:
            return
        audit_context = self.extract_audit_context(config)
        try:
            store = self.audit_store_factory()
            await asyncio.to_thread(
                store.record_tool_audit_log,
                server=policy.server,
                tool_name=policy.tool_name,
                decision=decision,
                args=args,
                thread_id=audit_context["thread_id"],
                run_id=audit_context["run_id"],
            )
        except Exception:
            return

    def extract_audit_context(self, config: RunnableConfig | None) -> dict[str, str | None]:
        if not config:
            return {"thread_id": None, "run_id": None}
        configurable = config.get("configurable") or {}
        metadata = config.get("metadata") or {}
        return {
            "thread_id": self._string_or_none(
                configurable.get("thread_id") or metadata.get("thread_id")
            ),
            "run_id": self._string_or_none(
                metadata.get("run_id")
                or configurable.get("run_id")
                or config.get("run_id")
            ),
        }

    def _string_or_none(self, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    def rejection_message(self, policy: ToolPolicy, message: Any = None) -> str:
        if policy.server == "rfem":
            prefix = "用户已拒绝执行 RFEM 工具调用。"
        else:
            prefix = "用户已拒绝执行工具调用。"
        if isinstance(message, str) and message.strip():
            return f"{prefix} 原因: {message.strip()}"
        return prefix
