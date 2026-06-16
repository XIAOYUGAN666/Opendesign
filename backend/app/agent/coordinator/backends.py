"""
协调器后端存储与状态管理模块。

实现了 Agent 运行时的存储后端接口，
负责将 Agent 的文件读写等操作映射到系统的真实存储或数据库中，
是 Agent 与持久化层交互的桥梁。
"""

from __future__ import annotations

from collections.abc import Mapping

from deepagents.backends import CompositeBackend, StateBackend, StoreBackend


def _trusted_runtime_identity(runtime: object) -> str:
    server_info = getattr(runtime, "server_info", None)
    user = getattr(server_info, "user", None)
    identity = getattr(user, "identity", None)
    return str(identity or "").strip()


def _runtime_context_value(runtime: object, name: str) -> str:
    context = getattr(runtime, "context", None)
    if isinstance(context, Mapping):
        value = context.get(name)
    else:
        value = getattr(context, name, None)
    return str(value or "").strip()


def _runtime_user_id(runtime: object) -> str:
    identity = _trusted_runtime_identity(runtime)
    if identity:
        return identity
    return _runtime_context_value(runtime, "user_id") or "local-user"


def _runtime_project_id(runtime: object) -> str:
    return _runtime_context_value(runtime, "project_id") or "local-project"


def memories_store_namespace(runtime: object) -> tuple[str, ...]:
    return (_runtime_user_id(runtime), "memories")


def project_store_namespace(runtime: object) -> tuple[str, ...]:
    return (_runtime_user_id(runtime), _runtime_project_id(runtime), "project")


def build_coordinator_backend() -> CompositeBackend:
    return CompositeBackend(
        default=StateBackend(),
        routes={
            "/memories/": StoreBackend(namespace=memories_store_namespace),
            "/project/": StoreBackend(namespace=project_store_namespace),
        },
    )
