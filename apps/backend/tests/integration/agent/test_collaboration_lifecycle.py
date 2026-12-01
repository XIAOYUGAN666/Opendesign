"""Verify the collaboration lifecycle against an actual LangGraph dev process."""

import json
from pathlib import Path
from uuid import uuid4

from langgraph.store.memory import InMemoryStore
from langgraph_sdk import get_client

from src.agent.subagents.collaboration.service import SubagentService
from src.agent.subagents.collaboration.tasks import MessageKind, TaskRecord, TaskRepository, WaitOutcome
from tests.support.agent_server_process import running_agent_server

_GRAPH = '''
from langchain_core.messages import AIMessage
from langgraph.graph import END, START, MessagesState, StateGraph


def respond(state):
    return {"messages": [AIMessage("Received: " + state["messages"][-1].text)]}


builder = StateGraph(MessagesState)
builder.add_node("respond", respond)
builder.add_edge(START, "respond")
builder.add_edge("respond", END)
graph = builder.compile()
'''


async def test_independent_child_and_parent_result_via_real_sdk(tmp_path):
    workspace = Path(__file__).resolve().parents[3]
    (tmp_path / "fixture.py").write_text(_GRAPH, encoding="utf8")
    (tmp_path / "langgraph.json").write_text(json.dumps({
        "dependencies": ["."],
        "graphs": {"agent": "./fixture.py:graph", "plugin_subagent": "./fixture.py:graph"},
        "env": {},
    }), encoding="utf8")
    journal = TaskRepository(InMemoryStore(), coordination_path=tmp_path / "coordination.sqlite")
    await journal.initialize_coordination()
    with running_agent_server(tmp_path, workspace_root=workspace) as server:
        async with get_client(url=server.url) as client:
            service = SubagentService(journal, client)
            workspace_id = uuid4()
            root = await journal.register_team(uuid4(), workspace_id, 1)
            parent_turn = await journal.reserve_turn(root, uuid4())
            record = TaskRecord(
                id=uuid4(), workspace_id=workspace_id, workspace_binding_version=1,
                parent_thread_id=root.thread_id, parent_run_id=parent_turn.logical_turn_id,
                role_id="sample@official:review", role_name="review", task_name="review",
                model="openai:gpt-6-luna", permission_profile="ask_user", permission_profile_revision=1,
            )
            assert await service.spawn_agent(root, parent_turn, record, "First", uuid4(), "review", []) == {
                "agent_path": "/root/review",
            }
            child = await journal.resolve_agent(root, "/root/review")
            launched = await journal.active_child_turn(child)
            await client.runs.join(str(child.thread_id), str(launched.run_id))
            assert await service.reconcile_child(child) == "completed"
            assert await service.wait_agent(root, parent_turn) is WaitOutcome.MAILBOX
            inherited = await journal.assign_pending(parent_turn)
            assert [(e.message.kind, e.message.sender, e.message.body) for e in inherited.entries] == [
                (MessageKind.RESULT, child, "Received: First"),
            ]
            await service.send_message(root, parent_turn, "review", "Read later", uuid4())
            assert len(await client.runs.list(str(child.thread_id))) == 1
            await service.followup_task(root, parent_turn, "review", "Second", uuid4())
            next_launch = await journal.active_child_turn(child)
            assert next_launch.run_id != launched.run_id
            await client.runs.join(str(child.thread_id), str(next_launch.run_id))
            transcript = await client.threads.get_state(str(child.thread_id))
            assert [message["content"] for message in transcript["values"]["messages"]] == [
                "First", "Received: First", "Read later", "Second", "Received: Second",
            ]
