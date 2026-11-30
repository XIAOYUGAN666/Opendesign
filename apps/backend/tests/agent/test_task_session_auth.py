from types import SimpleNamespace
from uuid import uuid4

import pytest

from src.interfaces.langgraph import auth


@pytest.mark.asyncio
async def test_task_sessions_are_read_only_and_bound_to_an_available_thread(
    monkeypatch,
):
    thread = str(uuid4())
    seen = []

    async def bound(thread_id):
        seen.append(thread_id)
        return {}, "binding"

    async def revalidate(binding):
        assert binding == "binding"

    monkeypatch.setattr(auth, "_bound_thread_metadata", bound)
    monkeypatch.setattr(auth, "_require_execution_version", lambda metadata: None)
    monkeypatch.setattr(auth, "_revalidate_binding", revalidate)

    def ctx(action):
        return SimpleNamespace(user=SimpleNamespace(identity="ui"), action=action)

    namespace = ("task-sessions", thread)
    assert await auth.allow_workspace_runtime_store(
        ctx("get"), {"namespace": namespace, "key": f"transcript:{thread}:call"}
    )
    assert await auth.allow_workspace_runtime_store(
        ctx("search"), {"namespace": namespace, "filter": {"kind": "summary"}}
    )
    assert not await auth.allow_workspace_runtime_store(
        ctx("put"), {"namespace": namespace, "key": f"summary:{thread}:call"}
    )
    assert not await auth.allow_workspace_runtime_store(
        ctx("search"), {"namespace": ("task-sessions",)}
    )
    assert not await auth.allow_workspace_runtime_store(
        ctx("search"), {"namespace": namespace}
    )
    assert not await auth.allow_workspace_runtime_store(
        ctx("get"), {"namespace": namespace, "key": "arbitrary"}
    )
    assert len(seen) == 2

    async def unavailable(thread_id):
        raise auth.Auth.exceptions.HTTPException(status_code=403, detail="unavailable")

    monkeypatch.setattr(auth, "_bound_thread_metadata", unavailable)
    assert not await auth.allow_workspace_runtime_store(
        ctx("get"), {"namespace": namespace, "key": f"transcript:{thread}:call"}
    )
