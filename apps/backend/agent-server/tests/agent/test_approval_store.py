import pytest
from langgraph.store.memory import InMemoryStore

from app.agent.params.middleware.approval.store_repository import (
    ApprovalStoreRepository,
    SETTINGS_KEY,
    SETTINGS_NAMESPACE,
    tool_namespace,
)
from app.agent.params.middleware.approval.types import ToolIdentity


class RaisingStore:
    async def aget(self, *args, **kwargs):
        raise RuntimeError("database credentials failed")


@pytest.mark.asyncio
async def test_missing_default_mode_resolves_to_auto() -> None:
    repository = ApprovalStoreRepository(InMemoryStore())

    assert await repository.get_default_mode() == "auto"


@pytest.mark.asyncio
async def test_tool_policy_is_scoped_by_connector_instance() -> None:
    repository = ApprovalStoreRepository(InMemoryStore())
    first = ToolIdentity("ci_first", "run_rfem_script")
    second = ToolIdentity("ci_second", "run_rfem_script")

    await repository.put_tool_policy(first, "always_allow")

    assert await repository.get_tool_policy(first) == "always_allow"
    assert await repository.get_tool_policy(second) is None


@pytest.mark.asyncio
async def test_store_failure_does_not_create_an_allow() -> None:
    repository = ApprovalStoreRepository(RaisingStore())

    result = await repository.try_get_tool_policy(ToolIdentity("ci", "tool"))

    assert result.available is False
    assert result.policy is None
    assert result.error_code == "store_unavailable"


@pytest.mark.asyncio
async def test_default_mode_write_is_versioned() -> None:
    store = InMemoryStore()
    repository = ApprovalStoreRepository(store)

    await repository.put_default_mode("manual")

    item = await store.aget(SETTINGS_NAMESPACE, SETTINGS_KEY)
    assert item is not None
    assert item.value == {"schema_version": 1, "default_mode": "manual"}
    assert SETTINGS_NAMESPACE == ("approval", "settings")
    assert tool_namespace(ToolIdentity("ci", "tool")) == ("approval", "tools", "ci")


@pytest.mark.asyncio
async def test_delete_connector_policies_only_removes_that_connector() -> None:
    repository = ApprovalStoreRepository(InMemoryStore())
    first = ToolIdentity("ci_first", "run_rfem_script")
    second = ToolIdentity("ci_second", "run_rfem_script")
    await repository.put_tool_policy(first, "block")
    await repository.put_tool_policy(second, "ask")

    await repository.delete_connector_policies("ci_first")

    assert await repository.get_tool_policy(first) is None
    assert await repository.get_tool_policy(second) == "ask"
