from __future__ import annotations

from types import SimpleNamespace

import pytest

from src.agent.workspace.sandbox.repository import SANDBOX_MAPPING_NAMESPACE
from src.interfaces.langgraph.auth import allow_workspace_runtime_store
from src.agent.permission_profile.types import PROFILE_KEY, PROFILE_NAMESPACE


def _context(identity: str):
    return SimpleNamespace(user=SimpleNamespace(identity=identity))


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["get", "search", "put"])
async def test_runtime_store_access_is_limited_to_the_sandbox_mapping_namespace(
    action: str,
) -> None:
    del action
    assert (
        await allow_workspace_runtime_store(
            _context("runtime"), {"namespace": SANDBOX_MAPPING_NAMESPACE}
        )
        is True
    )
    assert (
        await allow_workspace_runtime_store(
            _context("runtime"), {"namespace": ("workspace-runtime",)}
        )
        is False
    )
    assert (
        await allow_workspace_runtime_store(
            _context("runtime"), {"namespace": PROFILE_NAMESPACE, "key": PROFILE_KEY}
        )
        is True
    )
    assert (
        await allow_workspace_runtime_store(
            _context("ui"), {"namespace": SANDBOX_MAPPING_NAMESPACE}
        )
        is False
    )
