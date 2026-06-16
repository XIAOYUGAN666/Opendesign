"""
协调器（Coordinator）包初始化模块。

对外暴露主控 Agent（协调器）的核心组件，包括运行时上下文（Context）、
状态定义（State）以及构建协调器的工厂函数（Factory）。
"""

from app.agent.coordinator.context import OpenDesignRunContext
from app.agent.coordinator.factory import COORDINATOR_NAME, build_opendesign_coordinator
from app.agent.coordinator.state import OpenDesignCoordinatorState

__all__ = [
    "COORDINATOR_NAME",
    "OpenDesignCoordinatorState",
    "OpenDesignRunContext",
    "build_opendesign_coordinator",
]
