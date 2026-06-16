"""
能力（Capabilities）包初始化模块。

对外暴露用于管理 Agent 能力（即工具）的核心类和工厂函数。
主要包含 `CapabilityCatalog`（能力目录）、`CapabilityDescriptor`（能力描述符）以及 `build_capability_catalog`（构建能力目录的工厂函数）。
"""

from app.agent.capabilities.catalog import CapabilityCatalog, CapabilityDescriptor
from app.agent.capabilities.factory import build_capability_catalog

__all__ = [
    "CapabilityCatalog",
    "CapabilityDescriptor",
    "build_capability_catalog",
]
