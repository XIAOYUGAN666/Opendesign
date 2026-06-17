"""
工具安全与风险策略模块。

定义了评估不同工具风险等级的规则。通过检查工具的元数据
来判定该工具是否为“只读（read-only）”或“高风险（high-risk）”，
从而确保 Agent 在执行操作时保持在安全的边界范围内。
"""

from __future__ import annotations

from typing import Any


def _normalized_metadata(tool: Any) -> dict[str, Any]:
    metadata = getattr(tool, "metadata", None)
    return dict(metadata) if isinstance(metadata, dict) else {}


def _parse_bool(value: Any) -> bool | None:
    # 兼容性处理：由于外部接入的 MCP 服务器由不同语言编写，
    # 它们在序列化工具 metadata 时，经常将布尔值序列化成非标准的字符串（如 "yes", "on", "1"）。
    # 为了不漏掉高危工具的安全拦截，必须做全量字符串兼容。
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off"}:
            return False
        return None
    if value is None:
        return None
    return bool(value)


def _metadata_bool(metadata: dict[str, Any], *keys: str) -> bool | None:
    for key in keys:
        if key in metadata:
            return _parse_bool(metadata[key])
    return None


def is_read_only_tool(tool: Any) -> bool:
    """
    判断指定的工具是否为安全的“只读”工具。

    主要用于在执行前快速放行那些不会修改状态的工具（如查询、读取文件）。
    判断逻辑优先级：
    1. 优先读取系统明确声明的 `read_only` / `readOnlyHint`。
    2. 如果未声明，退避检查 `destructiveHint`（非破坏性则视为只读）。
    3. 最后检查 `risk_level` 是否被明确标记为 `read`。

    :param tool: 实现了基础接口或带有 metadata 属性的工具对象
    :return: 如果工具仅进行读取操作，无副作用，则返回 True
    """
    metadata = _normalized_metadata(tool)
    read_only = _metadata_bool(
        metadata,
        "read_only",
        "readOnlyHint",
        "readOnly",
        "readonly",
    )
    if read_only is not None:
        return read_only
    destructive = _metadata_bool(metadata, "destructiveHint", "destructive")
    if destructive is not None:
        return not destructive
    return str(metadata.get("risk_level") or "").strip().lower() == "read"


def is_high_risk_tool(tool: Any) -> bool:
    """
    判断指定的工具是否属于“高风险”操作，决定是否触发 HITL（人类在环）拦截。

    判断逻辑优先级：
    1. 优先读取系统明确声明的 `risk_level`，如果为 'high' 则判定为高危。
    2. 如果未声明，退避检查是否被标记为 `read_only`（只读工具必然不是高风险）。
    3. 最后检查外部 MCP 协议中常见的 `destructiveHint`（破坏性提示）。

    :param tool: 实现了基础接口或带有 metadata 属性的工具对象
    :return: 如果被判定为有风险（会修改数据/发起交易等），返回 True
    """
    metadata = _normalized_metadata(tool)
    risk_level = str(metadata.get("risk_level") or "").strip().lower()
    if risk_level == "high":
        return True
    if risk_level == "read":
        return False
    read_only = _metadata_bool(
        metadata,
        "read_only",
        "readOnlyHint",
        "readOnly",
        "readonly",
    )
    if read_only is not None:
        return not read_only
    destructive = _metadata_bool(metadata, "destructiveHint", "destructive")
    if destructive is not None:
        return destructive
    return False
