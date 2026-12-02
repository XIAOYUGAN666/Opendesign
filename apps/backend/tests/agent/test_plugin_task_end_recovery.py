"""Read the existing end intent without repeating graph or engineering actions."""

import asyncio
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from src.interfaces.langgraph.thread_execution_contract import EndTaskRequestV1
from src.interfaces.langgraph.approval_resume import ApprovalResumeCoordinator


def request_for(thread):
    return EndTaskRequestV1(
        threadId=str(thread),
        checkpointId="accepted-checkpoint",
        interruptIds=["first", "second"],
        requestId=str(uuid4()),
    )


@pytest.mark.parametrize("fault", ["thread", "request", "missing", "unknown", "ended"])
def test_end_state_rejects_contradictory_continuations(fault):
    from src.interfaces.langgraph.thread_execution_contract import EndTaskStateV1
    from pydantic import ValidationError

    thread = uuid4()
    request = request_for(thread)
    result = {
        "threadId": str(thread),
        "requestId": request.requestId,
        "status": "ending",
    }
    continuation = request.model_dump()
    if fault == "thread":
        continuation["threadId"] = str(uuid4())
    elif fault == "request":
        continuation["requestId"] = str(uuid4())
    elif fault == "missing":
        continuation = None
    else:
        result["status"] = "externalResultUnknown" if fault == "unknown" else "ended"
    with pytest.raises(ValidationError):
        EndTaskStateV1.model_validate(
            {"threadId": str(thread), "result": result, "continuation": continuation}
        )


@pytest.mark.asyncio
async def test_absent_end_intent_read_does_not_allocate_or_read_graph():
    coordinator = ApprovalResumeCoordinator(object())
    thread = uuid4()
    state = await coordinator.read_end_state(thread)
    assert state.model_dump() == {
        "threadId": str(thread),
        "result": None,
        "continuation": None,
    }
    assert coordinator._locks == {}
    assert coordinator._ending == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["ending", "externalResultUnknown", "ended"])
async def test_end_read_projects_only_safe_existing_intent(status):
    coordinator = ApprovalResumeCoordinator(object())
    thread = uuid4()
    request = request_for(thread)
    coordinator._locks[thread] = asyncio.Lock()
    coordinator._ending[thread] = SimpleNamespace(request=request, result=status)
    state = await coordinator.read_end_state(thread)
    assert state.result.model_dump() == {
        "threadId": str(thread),
        "requestId": request.requestId,
        "status": status,
    }
    if status == "ending":
        assert state.continuation == request
        assert state.continuation is not request
        state.continuation.interruptIds.append("local-only")
        assert request.interruptIds == ["first", "second"]
    else:
        assert state.continuation is None
    assert coordinator._ending[thread].result == status


@pytest.mark.asyncio
async def test_end_read_waits_for_same_owner_lock_and_cannot_read_another_thread():
    coordinator = ApprovalResumeCoordinator(object())
    thread = uuid4()
    request = request_for(thread)
    lock = coordinator._locks[thread] = asyncio.Lock()
    coordinator._ending[thread] = SimpleNamespace(request=request, result="ending")
    await lock.acquire()
    task = asyncio.create_task(coordinator.read_end_state(thread))
    await asyncio.sleep(0)
    assert not task.done()
    coordinator._ending[thread].result = "ended"
    lock.release()
    state = await task
    assert state.result.status == "ended"
    assert state.continuation is None
    unrelated = await coordinator.read_end_state(uuid4())
    assert unrelated.result is None


@pytest.mark.asyncio
async def test_end_read_http_uses_existing_ui_and_binding_authority(monkeypatch):
    import src.interfaces.langgraph.approval_resume as resume
    import src.interfaces.langgraph.auth as security
    from src.agent.runtime.run_config import GRAPH_SCHEMA_VERSION
    from src.interfaces.langgraph.app import app

    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:2024")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "read-test-ui")
    thread = uuid4()
    request = request_for(thread)
    coordinator = ApprovalResumeCoordinator(object())
    coordinator._locks[thread] = asyncio.Lock()
    coordinator._ending[thread] = SimpleNamespace(request=request, result="ending")
    monkeypatch.setattr(resume, "get_approval_resume_coordinator", lambda: coordinator)
    calls = []
    binding = object()

    async def bound(value):
        calls.append(("bound", value))
        return {"graph_schema_version": GRAPH_SCHEMA_VERSION}, binding

    async def revalidate(value):
        assert value is binding
        calls.append(("binding", value))

    monkeypatch.setattr(security, "_bound_thread_metadata", bound)
    monkeypatch.setattr(security, "_revalidate_binding", revalidate)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://127.0.0.1:2024"
    ) as client:
        path = f"/threads/{thread}/execution/end"
        denied = await client.get(
            path, headers={"authorization": "Bearer invalid-ui-token"}
        )
        assert denied.status_code == 403
        assert calls == []
        headers = {"authorization": "Bearer read-test-ui"}
        invalid = await client.get(path + "?retry=1", headers=headers)
        assert invalid.status_code == 400
        assert calls == []
        result = await client.get(path, headers=headers)
    assert result.status_code == 200
    assert result.json()["continuation"] == request.model_dump()
    assert calls == [("bound", thread), ("binding", binding)]


@pytest.mark.asyncio
@pytest.mark.parametrize("version", [None, "agent-chat-20261028"])
async def test_history_can_read_empty_end_state_for_old_threads(monkeypatch, version):
    import src.interfaces.langgraph.approval_resume as resume
    import src.interfaces.langgraph.auth as security
    from src.agent.workspace.api_client import AgentThreadReadError
    from src.interfaces.langgraph.app import app

    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:2024")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "read-test-ui")
    thread = uuid4()

    async def read_metadata(thread_id):
        if thread_id != thread:
            raise AgentThreadReadError("THREAD_NOT_FOUND", status_code=404)
        return {"graph_schema_version": version} if version else {}

    monkeypatch.setattr(security, "get_thread_metadata", read_metadata)
    monkeypatch.setattr(
        resume, "get_approval_resume_coordinator", lambda: ApprovalResumeCoordinator(object())
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://127.0.0.1:2024"
    ) as client:
        response = await client.get(
            f"/threads/{thread}/execution/end",
            headers={"authorization": "Bearer read-test-ui"},
        )
        denied = await client.get(
            f"/threads/{uuid4()}/execution/end",
            headers={"authorization": "Bearer invalid-ui-token"},
        )
        missing = await client.get(
            f"/threads/{uuid4()}/execution/end",
            headers={"authorization": "Bearer read-test-ui"},
        )
    assert response.status_code == 200
    assert response.json() == {"threadId": str(thread), "result": None, "continuation": None}
    assert denied.status_code == 403
    assert missing.status_code == 404
