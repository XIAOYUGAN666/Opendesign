"""Restart a real Agent Server and verify accepted steering state survives."""

import json
from pathlib import Path
from uuid import uuid4

import httpx
from langgraph.store.memory import InMemoryStore

from src.agent.subagents.collaboration.tasks import MessageKind, TaskRepository
from tests.support.agent_server_process import running_agent_server

_APP = '''
import os
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace

from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.store.memory import InMemoryStore
from starlette.applications import Starlette

from src.agent.subagents.collaboration.tasks import TaskRepository
from src.interfaces.langgraph.routes import thread_execution
from src.interfaces.langgraph import auth


def allow(request, role):
    assert role == "ui"
    if request.headers.get("authorization") == "Bearer " + os.environ["AGENT_SERVER_UI_TOKEN"]:
        return None
    from starlette.responses import JSONResponse
    return JSONResponse({"error": {"category": "forbidden"}}, 403)


async def metadata(thread_id):
    return {}, SimpleNamespace()


async def binding(value):
    pass


thread_execution.authorize = allow
auth._bound_thread_metadata = metadata
auth._require_execution_version = lambda _: None
auth._revalidate_binding = binding


@asynccontextmanager
async def lifespan(app):
    path = Path(os.environ["TEST_COLLABORATION_JOURNAL"])
    TaskRepository.configure(path)
    await TaskRepository(InMemoryStore(), coordination_path=path).initialize_coordination()
    try:
        yield
    finally:
        TaskRepository.configure(None)


app = Starlette(routes=thread_execution.routes, lifespan=lifespan)
builder = StateGraph(MessagesState)
builder.add_node("noop", lambda _: {})
builder.add_edge(START, "noop")
builder.add_edge("noop", END)
graph = builder.compile()
'''


async def test_accepted_steer_reconciles_after_agent_process_restart(tmp_path):
    backend = Path(__file__).resolve().parents[3]
    package = tmp_path / "application"
    package.mkdir()
    (package / "fixture.py").write_text(
        "import sys\nsys.path.insert(0, " + repr(str(backend)) + ")\n" + _APP,
        encoding="utf-8",
    )
    (package / "langgraph.json").write_text(
        json.dumps({
            "dependencies": ["."],
            "graphs": {"agent": "./fixture.py:graph"},
            "http": {"app": "./fixture.py:app"},
            "env": {},
        }),
        encoding="utf-8",
    )
    path = package / "coordination.sqlite"
    journal = TaskRepository(InMemoryStore(), coordination_path=path)
    await journal.initialize_coordination()
    root = await journal.register_team(uuid4(), uuid4(), 1)
    turn = await journal.reserve_turn(root, uuid4())
    message_id = uuid4()
    request = {
        "expectedLogicalTurnId": str(turn.logical_turn_id),
        "messageId": str(message_id),
        "text": "Continue in the current turn",
    }
    route = f"/threads/{root.thread_id}/execution/steer"
    environment = {"TEST_COLLABORATION_JOURNAL": str(path)}

    def steer(server, payload, token=None):
        headers = {"Authorization": "Bearer " + (token or server.ui_token)}
        return httpx.post(server.url + route, json=payload, headers=headers, timeout=10)

    with running_agent_server(package, workspace_root=backend, extra_env=environment) as first:
        assert steer(first, request, "bad").status_code == 403
        accepted = steer(first, request).raise_for_status().json()
        assert accepted == {
            "threadId": str(root.thread_id), "logicalTurnId": str(turn.logical_turn_id),
            "messageId": str(message_id), "status": "accepted",
        }
        first_pid = first.process.pid
    with running_agent_server(package, workspace_root=backend, extra_env=environment) as second:
        assert second.process.pid != first_pid
        assert steer(second, request).raise_for_status().json() == accepted
        batch = await journal.assign_pending(turn)
        assert [(item.message.kind, item.message.id) for item in batch.entries] == [(MessageKind.STEER, message_id)]
        await journal.ack_checkpoint(turn, (batch.entries[0].sequence,))
        assert (await journal.assign_pending(turn)).entries == ()
        assert steer(second, request).raise_for_status().json() == accepted
        assert (await journal.assign_pending(turn)).entries == ()
