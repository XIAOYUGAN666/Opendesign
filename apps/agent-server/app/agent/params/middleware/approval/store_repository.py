from __future__ import annotations

from dataclasses import dataclass

from langgraph.store.base import BaseStore

from app.agent.params.context_schema.types import ApprovalMode
from app.agent.params.middleware.approval.types import ToolIdentity, ToolPolicy

SETTINGS_NAMESPACE = ("opendesign", "approval", "settings")
SETTINGS_KEY = "defaults"
TOOLS_NAMESPACE_PREFIX = ("opendesign", "approval", "tools")
SCHEMA_VERSION = 1
_POLICIES = frozenset({"always_allow", "ask", "block"})
_MODES = frozenset({"manual", "auto", "skip"})


def tool_namespace(identity: ToolIdentity) -> tuple[str, ...]:
    return (*TOOLS_NAMESPACE_PREFIX, identity.connector_instance_id)


@dataclass(frozen=True)
class DefaultModeReadResult:
    available: bool
    mode: ApprovalMode
    error_code: str | None = None


@dataclass(frozen=True)
class ToolPolicyReadResult:
    available: bool
    policy: ToolPolicy | None
    error_code: str | None = None


class ApprovalStoreRepository:
    def __init__(self, store: BaseStore | None) -> None:
        self._store = store

    async def get_default_mode(self) -> ApprovalMode:
        if self._store is None:
            return "auto"
        item = await self._store.aget(SETTINGS_NAMESPACE, SETTINGS_KEY)
        value = item.value if item is not None else {}
        mode = value.get("default_mode")
        return mode if mode in _MODES else "auto"

    async def try_get_default_mode(self) -> DefaultModeReadResult:
        try:
            return DefaultModeReadResult(True, await self.get_default_mode())
        except Exception:
            return DefaultModeReadResult(False, "auto", "store_unavailable")

    async def put_default_mode(self, mode: ApprovalMode) -> None:
        if self._store is None:
            raise RuntimeError("LangGraph Store is unavailable")
        await self._store.aput(
            SETTINGS_NAMESPACE,
            SETTINGS_KEY,
            {"schema_version": SCHEMA_VERSION, "default_mode": mode},
            index=False,
        )

    async def get_tool_policy(self, identity: ToolIdentity) -> ToolPolicy | None:
        if self._store is None:
            return None
        item = await self._store.aget(tool_namespace(identity), identity.tool_name)
        value = item.value if item is not None else {}
        policy = value.get("policy")
        return policy if policy in _POLICIES else None

    async def try_get_tool_policy(self, identity: ToolIdentity) -> ToolPolicyReadResult:
        try:
            return ToolPolicyReadResult(True, await self.get_tool_policy(identity))
        except Exception:
            return ToolPolicyReadResult(False, None, "store_unavailable")

    async def put_tool_policy(self, identity: ToolIdentity, policy: ToolPolicy) -> None:
        if self._store is None:
            raise RuntimeError("LangGraph Store is unavailable")
        await self._store.aput(
            tool_namespace(identity),
            identity.tool_name,
            {"schema_version": SCHEMA_VERSION, "policy": policy},
            index=False,
        )

    async def delete_connector_policies(self, connector_instance_id: str) -> None:
        if self._store is None:
            raise RuntimeError("LangGraph Store is unavailable")

        namespace = (*TOOLS_NAMESPACE_PREFIX, connector_instance_id)
        offset = 0
        page_size = 100
        while True:
            items = await self._store.asearch(namespace, limit=page_size, offset=offset)
            for item in items:
                await self._store.adelete(item.namespace, item.key)
            if len(items) < page_size:
                return
            offset += len(items)
