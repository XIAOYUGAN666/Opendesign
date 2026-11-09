import asyncio
import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from time import monotonic
from uuid import UUID, uuid4

import httpx
import pytest
from app.agent.params.middleware.run_activity import RunActivityMiddleware
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.definition import (
    create_knowledge_researcher,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
)
from app.agent.run_config import GRAPH_SCHEMA_VERSION, normalize_run_config
from deepagents import create_deep_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables.config import ensure_config
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command, interrupt
from langgraph_sdk import get_sync_client

from tests.fixtures.knowledge_subagent_agent import (
    DeterministicChildModel,
    SyntheticSearchClient,
)
from tests.support.agent_server_process import running_agent_server


class ParentModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


def wave(ids):
    return AIMessage(
        content="",
        tool_calls=[
            {
                "id": task_id,
                "name": "task",
                "args": {
                    "subagent_type": "knowledge-researcher",
                    "description": task_id,
                },
            }
            for task_id in ids
        ],
    )


@dataclass
class InvocationProbe(AgentMiddleware):
    active: int = 0
    samples: list[tuple[str, str, float, int]] = field(default_factory=list)
    configs: list[dict] = field(default_factory=list)

    async def awrap_tool_call(self, request, handler):
        if request.tool_call["name"] != "task":
            return await handler(request)
        task_id = request.tool_call["id"]
        self.configs.append(ensure_config())
        self.active += 1
        self.samples.append((task_id, "enter", monotonic(), self.active))
        try:
            return await handler(request)
        finally:
            self.active -= 1
            self.samples.append((task_id, "exit", monotonic(), self.active))


class ControlledSearch(SyntheticSearchClient):
    def __init__(self):
        self.started = asyncio.Queue()
        self.gates = {f"task-{index}": asyncio.Event() for index in range(6)}

    async def search_context(self, context_id, request):
        query = request.queries[0].text
        await self.started.put(query)
        await self.gates[query].wait()
        return await super().search_context(context_id, request)


def graph(client, probe, *, responses, checkpointer=None):
    child = create_knowledge_researcher(
        model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(thread_id=UUID(int=1), logical_run_id=UUID(int=2)),
        model=DeterministicChildModel(),
        client=client,
    )
    return create_deep_agent(
        model=ParentModel(responses=responses),
        subagents=[child],
        middleware=[probe, RunActivityMiddleware(effective_run_context=None)],
        checkpointer=checkpointer,
    ).with_config(normalize_run_config(None))


@pytest.mark.asyncio
async def test_recoverable_business_failure_keeps_the_other_real_branch_result():
    class Service(SyntheticSearchClient):
        async def search_context(self, context_id, request):
            if request.queries[0].text == "failed":
                raise KnowledgeSearchClientError("qdrant_unavailable")
            return await super().search_context(context_id, request)

    agent = graph(
        Service(),
        InvocationProbe(),
        responses=[wave(["success", "failed"]), AIMessage(content="done")],
    )
    state = await agent.ainvoke({"messages": [HumanMessage(content="go")]})
    results = {
        m.tool_call_id: m.content
        for m in state["messages"]
        if isinstance(m, ToolMessage)
    }
    assert json.loads(results["success"])["answer"] == "合成跨度为 12 米。"
    assert not json.loads(results["failed"])["citations"]
    assert "structured_response" not in state and "knowledge_deadline" not in state
    assert not any(
        key in state
        for key in (
            "jump_to",
            "run_model_call_count",
            "run_tool_call_count",
            "thread_approval_grants",
        )
    )


@pytest.mark.asyncio
async def test_unhandled_graph_error_resume_reuses_successful_pending_write():
    class Service(SyntheticSearchClient):
        def __init__(self):
            self.calls = Counter()
            self.success_started = asyncio.Event()
            self.fail_once = True

        async def search_context(self, context_id, request):
            query = request.queries[0].text
            self.calls[query] += 1
            if query == "success":
                self.success_started.set()
            else:
                await self.success_started.wait()
                await asyncio.sleep(0.1)
                if self.fail_once:
                    self.fail_once = False
                    raise RuntimeError("unhandled program defect")
            return await super().search_context(context_id, request)

    service = Service()
    agent = graph(
        service,
        InvocationProbe(),
        responses=[wave(["success", "failed"]), AIMessage(content="done")],
        checkpointer=InMemorySaver(),
    )
    config = {"configurable": {"thread_id": str(uuid4())}}
    with pytest.raises(RuntimeError, match="unhandled program defect"):
        await agent.ainvoke({"messages": [HumanMessage(content="go")]}, config)
    snapshot = await agent.aget_state(config)
    assert any(task.result for task in snapshot.tasks)
    state = await agent.ainvoke(None, config)
    assert service.calls == {"success": 1, "failed": 2}
    results = [m for m in state["messages"] if isinstance(m, ToolMessage)]
    assert {m.tool_call_id for m in results} == {"success", "failed"}
    assert all(json.loads(m.content)["answer"] == "合成跨度为 12 米。" for m in results)


async def test_standard_compiled_child_reaches_three_defers_fourth_and_allows_later_wave():
    client, probe = ControlledSearch(), InvocationProbe()
    agent = graph(
        client,
        probe,
        responses=[
            wave([f"task-{i}" for i in range(4)]),
            wave(["task-4", "task-5"]),
            AIMessage(content="done"),
        ],
    )
    running = asyncio.create_task(
        agent.ainvoke(
            {"messages": [HumanMessage(content="go")]},
            normalize_run_config({"max_concurrency": 99}),
        )
    )
    try:
        async with asyncio.timeout(10):
            first = [await client.started.get() for _ in range(3)]
            assert set(first) == {"task-0", "task-1", "task-2"}
            assert client.started.empty()
            # Release out of order; the fourth must use this actual freed slot.
            client.gates["task-1"].set()
            assert await client.started.get() == "task-3"
            for task_id in ("task-3", "task-0", "task-2"):
                client.gates[task_id].set()
            later = [await client.started.get() for _ in range(2)]
            assert set(later) == {"task-4", "task-5"}
            for task_id in later:
                client.gates[task_id].set()
            result = await running
    finally:
        if not running.done():
            running.cancel()
            with pytest.raises(asyncio.CancelledError):
                await running
    assert max(sample[3] for sample in probe.samples) == 3
    assert all(sample[3] <= 3 for sample in probe.samples)
    timestamps = {(task, event): stamp for task, event, stamp, _ in probe.samples}
    assert timestamps["task-3", "enter"] >= timestamps["task-1", "exit"]
    assert {task for task, event, _, _ in probe.samples if event == "exit"} == {
        f"task-{index}" for index in range(6)
    }
    assert all(config["max_concurrency"] == 3 for config in probe.configs)
    assert {
        message.tool_call_id
        for message in result["messages"]
        if isinstance(message, ToolMessage)
    } >= {f"task-{index}" for index in range(6)}


class InterruptingSearch(SyntheticSearchClient):
    def __init__(self):
        self.calls = Counter()
        self.completed = asyncio.Event()

    async def search_context(self, context_id, request):
        task = request.queries[0].text
        if task == "approval":
            await self.completed.wait()
            interrupt({"question": "approve child search"})
        self.calls[task] += 1
        result = await super().search_context(context_id, request)
        if task == "completed":
            self.completed.set()
        return result


async def test_parent_resume_preserves_successful_pending_writes():
    client, probe = InterruptingSearch(), InvocationProbe()
    agent = graph(
        client,
        probe,
        responses=[wave(["completed", "approval"]), AIMessage(content="done")],
        checkpointer=InMemorySaver(),
    )
    config = normalize_run_config(
        {"configurable": {"thread_id": "native-child-resume"}}
    )
    paused = await agent.ainvoke({"messages": [HumanMessage(content="go")]}, config)
    assert len(paused["__interrupt__"]) == 1
    assert client.calls == {"completed": 1}
    pending = await agent.aget_state(config)
    assert any(task.result for task in pending.tasks)
    result = await agent.ainvoke(
        Command(resume={paused["__interrupt__"][0].id: True}), config
    )
    assert result["messages"][-1].content == "done"
    assert client.calls == {"completed": 1, "approval": 1}


@pytest.mark.parametrize(
    "mode", ["create", "wait", "stream", "protocol", "resume", "protocol-resume"]
)
def test_actual_agent_server_worker_and_compiled_task_apply_concurrency_three(
    tmp_path, mode
):
    """Real SDK/HTTP/worker, with only retrieval and model I/O replaced."""
    workspace = Path(__file__).resolve().parents[2]
    fixture = tmp_path / "application.py"
    fixture.write_text(
        (workspace / "tests/fixtures/subagent_concurrency_server.py").read_text(
            encoding="utf-8"
        ),
        encoding="utf-8",
    )
    (tmp_path / "langgraph.json").write_text(
        json.dumps(
            {
                "dependencies": [str(workspace)],
                "graphs": {"agent": "./application.py:agent"},
                "env": {},
                "auth": {"path": "./application.py:auth", "disable_studio_auth": True},
                "http": {
                    "app": "./application.py:app",
                    "middleware_order": "auth_first",
                },
            }
        ),
        encoding="utf-8",
    )
    with running_agent_server(
        tmp_path,
        workspace_root=workspace,
        extra_env={"PYTHONPATH": str(workspace), "E2B_API_KEY": "fixture-only"},
    ) as server:
        client = get_sync_client(
            url=server.url, headers={"Authorization": "Bearer " + server.ui_token}
        )
        thread = client.threads.create(
            metadata={
                "graph_id": "agent",
                "workspace_id": str(uuid4()),
                "workspace_binding_version": 1,
            }
        )
        assert (
            client.threads.get(thread["thread_id"])["metadata"]["graph_schema_version"]
            == GRAPH_SCHEMA_VERSION
        )
        client.threads.update(thread["thread_id"], metadata={"title": "compatible"})
        with httpx.Client(
            base_url=server.url, headers={"Authorization": "Bearer " + server.ui_token}
        ) as http:
            assert (
                http.patch(
                    f"/threads/{thread['thread_id']}",
                    json={"metadata": {"graph_schema_version": "forged"}},
                ).status_code
                == 422
            )
            for path in ("/runs", "/runs/wait", "/runs/stream", "/runs/batch"):
                body = {"assistant_id": "agent", "input": {"messages": []}}
                response = http.post(
                    path, json=[body] if path.endswith("/batch") else body
                )
                assert response.status_code in {403, 422}, (path, response.status_code)
        arguments = {
            "input": {
                "messages": [
                    {
                        "role": "user",
                        "content": "interrupt" if "resume" in mode else "go",
                    }
                ]
            },
            "config": {"max_concurrency": 99},
        }
        if mode in {"protocol", "protocol-resume"}:
            with httpx.Client(
                base_url=server.url,
                headers={"Authorization": "Bearer " + server.ui_token},
            ) as http:
                started = http.post(
                    f"/threads/{thread['thread_id']}/commands",
                    json={
                        "id": 1,
                        "method": "run.start",
                        "params": {"assistant_id": "agent", **arguments},
                    },
                )
                assert started.status_code == 200, started.text
                command = started.json()
                assert command["type"] == "success", command
                client.runs.join(thread["thread_id"], command["result"]["run_id"])
                if mode == "protocol-resume":
                    pending = client.threads.get_state(thread["thread_id"])
                    pending_interrupts = [
                        item for task in pending["tasks"] for item in task["interrupts"]
                    ]
                    assert len(pending_interrupts) == 1
                    resumed = http.post(
                        f"/threads/{thread['thread_id']}/commands",
                        json={
                            "id": 2,
                            "method": "input.respond",
                            "params": {
                                "namespace": [],
                                "interrupt_id": pending_interrupts[0]["id"],
                                "response": True,
                                "config": {"max_concurrency": 99},
                            },
                        },
                    )
                    assert resumed.status_code == 200, resumed.text
                    response = resumed.json()
                    assert response["type"] == "success", response
                    resumed_run = client.runs.list(thread["thread_id"], limit=1)[0]
                    assert resumed_run["run_id"] != command["result"]["run_id"]
                    client.runs.join(thread["thread_id"], resumed_run["run_id"])
                result = client.threads.get_state(thread["thread_id"])["values"]
        elif mode == "resume":
            paused = client.runs.wait(thread["thread_id"], "agent", **arguments)
            pending = client.threads.get_state(thread["thread_id"])
            assert any(task.get("result") for task in pending["tasks"])
            assert len(paused["__interrupt__"]) == 1
            result = client.runs.wait(
                thread["thread_id"],
                "agent",
                command={"resume": {paused["__interrupt__"][0]["id"]: True}},
                config={"max_concurrency": 99},
            )
        elif mode == "create":
            run = client.runs.create(thread["thread_id"], "agent", **arguments)
            client.runs.join(thread["thread_id"], run["run_id"])
            result = client.threads.get_state(thread["thread_id"])["values"]
        elif mode == "wait":
            result = client.runs.wait(thread["thread_id"], "agent", **arguments)
        else:
            chunks = list(
                client.runs.stream(
                    thread["thread_id"], "agent", stream_mode="values", **arguments
                )
            )
            result = [chunk.data for chunk in chunks if chunk.event == "values"][-1]
        report = json.loads(result["messages"][-1]["content"])
        assert report["worker_limit"] == 3
        if "resume" in mode:
            assert report["task_limits"] == [3]
            assert report["business_calls"] == {"completed": 1, "approval": 1}
        else:
            assert report["task_limits"] == [3] * 6
            assert max(sample[3] for sample in report["samples"]) == 3
            assert (
                len([sample for sample in report["samples"] if sample[1] == "exit"])
                == 6
            )
