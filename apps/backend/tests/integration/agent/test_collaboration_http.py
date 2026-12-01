from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from langgraph.store.memory import InMemoryStore
from starlette.applications import Starlette

from src.agent.subagents.collaboration.tasks import (
    MailboxMessage,
    MessageKind,
    SteerError,
    TaskRepository,
)


async def test_root_pause_route_binds_both_run_identities(tmp_path, monkeypatch):
    from src.agent.subagents.collaboration import service
    from src.interfaces.langgraph import auth
    from src.interfaces.langgraph.routes.thread_execution import routes

    store = InMemoryStore()
    repository = TaskRepository(store, coordination_path=tmp_path / "root-pause.sqlite")
    await repository.initialize_coordination()
    root = await repository.register_team(uuid4(), uuid4(), 1)
    physical = uuid4()
    turn = await repository.track_root_run(root, uuid4(), physical, steerable=True)

    async def bound(thread_id):
        assert thread_id == root.thread_id
        return {}, "binding"

    async def revalidate(binding):
        assert binding == "binding"

    async def get_run(thread_id, run_id):
        assert thread_id == str(root.thread_id)
        return {"status": "running"}

    @asynccontextmanager
    async def client():
        yield SimpleNamespace(store=store, runs=SimpleNamespace(get=get_run))

    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:8123")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "fixture-ui-token")
    monkeypatch.setattr(auth, "_bound_thread_metadata", bound)
    monkeypatch.setattr(auth, "_revalidate_binding", revalidate)
    monkeypatch.setattr(auth, "_require_execution_version", lambda value: None)
    monkeypatch.setattr(service, "child_client", client)
    monkeypatch.setattr(TaskRepository, "configured", classmethod(lambda cls, store: repository))
    path = f"/threads/{root.thread_id}/execution/{turn.logical_turn_id}/pause"
    headers = {"Authorization": "Bearer fixture-ui-token"}
    transport = httpx.ASGITransport(app=Starlette(routes=routes))
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8123") as http:
        unauthorized = await http.get(path, headers={"Authorization": "Bearer invalid"})
        assert unauthorized.status_code == 403
        stale = await http.post(path, headers=headers, json={"transportRunId": str(uuid4()), "paused": True})
        assert stale.status_code == 409
        command = {"transportRunId": str(physical), "paused": True}
        requested = await http.post(path, headers=headers, json=command)
        assert requested.json() == {
            "threadId": str(root.thread_id), "logicalTurnId": str(turn.logical_turn_id), "state": "pausing",
        }
        assert await repository.root_pause_state(turn, reach_boundary=True) == "paused"
        assert (await http.get(path, headers=headers)).json()["state"] == "paused"
        resumed = await http.post(path, headers=headers, json={**command, "paused": False})
        assert resumed.json()["state"] == "running"
        assert await repository.active_root_runs() == ((turn, physical),)


async def test_steer_is_bound_to_the_current_root_and_retry_is_idempotent(tmp_path):
    repository = TaskRepository(InMemoryStore(), coordination_path=tmp_path / "steer.sqlite")
    await repository.initialize_coordination()
    root = await repository.register_team(uuid4(), uuid4(), 1)
    child = await repository.reserve_spawn(root, "child", uuid4(), uuid4())
    await repository.commit_spawn(child)
    await repository.reserve_turn(child, uuid4())
    root_turn = await repository.reserve_turn(root, uuid4())
    message_id = uuid4()
    steer = await repository.enqueue_steer(root, root_turn, message_id, "Continue differently")
    assert steer.message.kind is MessageKind.STEER
    assert steer == await repository.enqueue_steer(root, root_turn, message_id, "Continue differently")
    with pytest.raises(SteerError, match="steerMessageConflict"):
        await repository.enqueue_steer(root, root_turn, message_id, "Other content")
    with pytest.raises(SteerError, match="steerUnavailable"):
        await repository.enqueue_steer(child, root_turn, uuid4(), "Denied")
    await repository.finalize_turn(root_turn)
    next_turn = await repository.reserve_turn(root, uuid4())
    with pytest.raises(SteerError, match="steerStaleTurn"):
        await repository.enqueue_steer(root, root_turn, uuid4(), "Unsent")
    assert not await repository.has_steer(next_turn)
    assert steer == await repository.enqueue_steer(root, root_turn, message_id, "Continue differently")


async def test_checkpoint_confirmation_survives_reopening_coordination_store(tmp_path):
    path = tmp_path / "restart.sqlite"
    first = TaskRepository(InMemoryStore(), coordination_path=path)
    await first.initialize_coordination()
    workspace = uuid4()
    root = await first.register_team(uuid4(), workspace, 2)
    child = await first.reserve_spawn(root, "child", uuid4(), uuid4())
    await first.commit_spawn(child)
    turn = await first.reserve_turn(child, uuid4())
    msg = MailboxMessage(uuid4(), root, child, MessageKind.FOLLOWUP, "Persisted")
    received = await first.enqueue(msg)
    assert (await first.assign_pending(turn)).entries == (received,)
    previous = await first.begin_sample(turn, through=received.sequence)
    assert await first.admit_tool(previous, "old", action_key="external-action") == "admitted"
    reopened = TaskRepository(InMemoryStore(), coordination_path=path)
    await reopened.initialize_coordination()
    assert await reopened.agent_for_thread(child.thread_id) == child
    assert await reopened.enqueue(msg) == received
    assert (await reopened.assign_pending(turn)).entries == (received,)
    await reopened.ack_checkpoint(turn, (received.sequence,))
    assert not (await reopened.assign_pending(turn)).entries
    assert await reopened.admit_tool(previous, "different", action_key="external-action") == "result_unknown"
    with pytest.raises(PermissionError):
        await reopened.register_team(root.thread_id, workspace, 3)
