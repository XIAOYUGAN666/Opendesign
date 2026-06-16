"""
人类在环（Human-In-The-Loop, HITL）与中断策略模块。

定义了拦截高风险工具调用的策略规则。通过 `RuntimeMcpToolPolicy` 和静态中断策略，
决定哪些工具在执行前需要暂停并等待人类用户的审批（Approve/Reject/Edit），
是系统安全执行的关键防线。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from langchain_core.tools import BaseTool

from app.agent.capabilities.policy import is_high_risk_tool
from app.modules.connectors.manifest import canonical_capability_name
from app.modules.connectors.profiles import resolve_profile_tool_names


@dataclass(frozen=True, slots=True)
class RuntimeMcpToolPolicy:
    known_tool_names: frozenset[str]
    read_only_tool_names: frozenset[str]
    high_risk_tool_names: frozenset[str]


def build_interrupt_policy(tools: Sequence[BaseTool]) -> dict[str, dict[str, list[str]]]:
    """
    基于给定的工具列表静态构建中断（HITL）策略。

    遍历传入的工具集，识别出所有被标记为“高风险”的工具，
    并为它们强制附加审批卡点（必须通过 approve/edit/reject 决策流），
    防止 Agent 自主执行具有破坏性的操作。
    """
    policy: dict[str, dict[str, list[str]]] = {}
    for tool in tools:
        if is_high_risk_tool(tool):
            policy[str(tool.name)] = {"allowed_decisions": ["approve", "edit", "reject"]}
    return policy


def _allow_decisions() -> dict[str, list[str]]:
    return {"allowed_decisions": ["approve", "edit", "reject"]}


def _manifest_tool_universe(
    manifest: Any,
    discovered_tool_names: set[str],
) -> set[str]:
    universe = set(discovered_tool_names)
    for profile in getattr(manifest, "profiles", {}).values():
        for raw_tool_name in getattr(profile, "tools", []):
            universe.add(canonical_capability_name(manifest.id, str(raw_tool_name)))
        for raw_tool_name in getattr(profile, "disabled_tools", []):
            universe.add(canonical_capability_name(manifest.id, str(raw_tool_name)))
    for raw_tool_name in getattr(manifest, "tools", {}):
        universe.add(canonical_capability_name(manifest.id, str(raw_tool_name)))
    return universe


def build_runtime_mcp_tool_policy(service: Any) -> RuntimeMcpToolPolicy:
    known_tool_names: set[str] = set()
    read_only_tool_names: set[str] = set()
    explicit_high_risk_names: set[str] = set()
    manifests = getattr(service, "manifests", {})
    for connector_id, manifest in manifests.items():
        capabilities = service.capabilities(connector_id)
        discovered_tools = capabilities.get("tools", []) if isinstance(capabilities, dict) else []
        discovered_tool_names = {
            str(item.get("canonical_name") or "").strip()
            for item in discovered_tools
            if isinstance(item, dict) and str(item.get("canonical_name") or "").strip()
        }
        universe = _manifest_tool_universe(manifest, discovered_tool_names)
        known_tool_names.update(universe)
        if "read_only" in getattr(manifest, "profiles", {}):
            read_only_tool_names.update(resolve_profile_tool_names(manifest, "read_only", universe))

        for profile_name in getattr(manifest, "profiles", {}):
            if profile_name == "read_only":
                continue
            profile_names = set(resolve_profile_tool_names(manifest, profile_name, universe))
            explicit_high_risk_names.update(profile_names - read_only_tool_names)

        for tool_name, config in getattr(manifest, "tools", {}).items():
            if not isinstance(config, dict):
                continue
            canonical_name = canonical_capability_name(manifest.id, str(tool_name))
            risk_level = str(config.get("risk_level") or "").strip().lower()
            if risk_level == "read":
                read_only_tool_names.add(canonical_name)
            elif risk_level == "high":
                explicit_high_risk_names.add(canonical_name)

        for item in discovered_tools:
            if not isinstance(item, dict):
                continue
            canonical_name = str(item.get("canonical_name") or "").strip()
            if not canonical_name:
                continue
            risk_level = str(item.get("risk_level") or "").strip().lower()
            if risk_level == "read":
                read_only_tool_names.add(canonical_name)
            elif risk_level == "high":
                explicit_high_risk_names.add(canonical_name)

    high_risk_tool_names = (known_tool_names - read_only_tool_names) | explicit_high_risk_names
    read_only_tool_names.difference_update(high_risk_tool_names)
    return RuntimeMcpToolPolicy(
        known_tool_names=frozenset(known_tool_names),
        read_only_tool_names=frozenset(read_only_tool_names),
        high_risk_tool_names=frozenset(high_risk_tool_names),
    )


def build_runtime_mcp_interrupt_policy(
    service_or_policy: Any,
) -> dict[str, dict[str, list[str]]]:
    runtime_policy = (
        service_or_policy
        if isinstance(service_or_policy, RuntimeMcpToolPolicy)
        else build_runtime_mcp_tool_policy(service_or_policy)
    )
    policy: dict[str, dict[str, list[str]]] = {}
    for tool_name in sorted(runtime_policy.high_risk_tool_names):
        policy[tool_name] = _allow_decisions()

    return policy
