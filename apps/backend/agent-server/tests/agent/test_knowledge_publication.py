import json
from uuid import uuid4

import pytest
from pydantic import Field
from langchain.agents import create_agent as official_create_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from deepagents import create_deep_agent
from langchain.agents.middleware import AgentMiddleware
from app.agent.params.middleware.knowledge_citations.middleware import KnowledgeCitationsMiddleware

from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher import definition
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext
from tests.agent.test_knowledge_researcher_tool import FakeClient


PROBE = "REJECTED_CANDIDATE_PROBE"


class Model(FakeMessagesListChatModel):
    # A model copy must share this test-only invocation cursor, as a real
    # provider keeps its service/client independently of disable_streaming.
    cursor: list[int] = Field(default_factory=lambda: [0])

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.i = self.cursor[0] % len(self.responses)
        result = super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
        self.cursor[0] += 1
        self.i %= len(self.responses)
        return result


def serialized(value):
    if hasattr(value, "model_dump"):
        return serialized(value.model_dump())
    if isinstance(value, dict):
        return {str(k): serialized(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [serialized(v) for v in value]
    return value


@pytest.mark.asyncio
@pytest.mark.parametrize("malformed", [False, True])
async def test_child_rejected_candidate_never_appears_in_public_messages_updates_values_or_checkpoint(monkeypatch, malformed):
    args = {"summary": PROBE + " [" + "b" * 64 + ":invented]",
            "cited_source_ids": ["b" * 64 + ":invented"], "limitations": []}
    if malformed:
        args["model_claimed_authority"] = PROBE
    model = Model(responses=[
        AIMessage(content="公开检索观察", tool_calls=[{"id": "search-1", "name": "search_knowledge", "args": {"query": "question"}}]),
        AIMessage(content=PROBE, tool_calls=[{"id": "draft-1", "name": "KnowledgeResearchDraft", "args": args}]),
    ])
    saver = InMemorySaver()
    monkeypatch.setattr(definition, "create_agent", lambda **kwargs: official_create_agent(**kwargs, checkpointer=saver))
    child = definition.create_knowledge_researcher(model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(), model=model, client=FakeClient())
    config = {"configurable": {"thread_id": str(uuid4())}}
    observations = [event async for event in child["runnable"].wrapped_graph.astream(
        {"messages": [HumanMessage(content="question")]}, config,
        stream_mode=["messages", "updates", "values", "custom"], subgraphs=True)]
    snapshot = await child["runnable"].wrapped_graph.aget_state(config)
    public = json.dumps(serialized([observations, snapshot.values]), ensure_ascii=False, default=str)
    assert "公开检索观察" in public
    assert model.cursor[0] == 2  # The rejected candidate actually ran.
    assert PROBE not in public
    assert snapshot.values["structured_response"].outcome == "failed"
    assert PROBE not in snapshot.values["structured_response"].summary


@pytest.mark.asyncio
@pytest.mark.parametrize("valid", [False, True])
async def test_real_parent_task_and_dynamic_root_model_release_only_validated_outputs(valid):
    key = "a" * 64 + ":key1"
    child_model = Model(responses=[
        AIMessage(content="公开检索观察", tool_calls=[{"id": "search-1", "name": "search_knowledge", "args": {"query": "question"}}]),
        AIMessage(content="", tool_calls=[{"id": "draft-1", "name": "KnowledgeResearchDraft", "args": {
            "summary": f"Safe child [{key}]", "cited_source_ids": [key], "limitations": []}}]),
    ])
    child = definition.create_knowledge_researcher(model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(), model=child_model, client=FakeClient())
    chosen = Model(responses=[
        AIMessage(content="委派观察", tool_calls=[{"id": "task-1", "name": "task", "args": {
            "subagent_type": child["name"], "description": "question"}}]),
        AIMessage(content=f"Grounded [{key}]" if valid else PROBE, id="real-final"),
    ])
    class DynamicModel(AgentMiddleware):
        async def awrap_model_call(self, request, handler):
            return await handler(request.override(model=chosen))

    graph = create_deep_agent(model=Model(responses=[AIMessage(content="unused")]),
        subagents=[child], middleware=[DynamicModel(), KnowledgeCitationsMiddleware(knowledge_subagent_name=child["name"])],
        checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": str(uuid4())}}
    observations = [event async for event in graph.astream({"messages": [HumanMessage(content="question")]}, config,
        stream_mode=["messages", "updates", "values", "custom"], subgraphs=True)]
    snapshot = await graph.aget_state(config)
    public = json.dumps(serialized([observations, snapshot.values]), ensure_ascii=False, default=str)
    assert PROBE not in public
    assert "公开检索观察" in public and "委派观察" in public
    assert snapshot.values["messages"][-1].id == "real-final"
    assert chosen.disable_streaming is False
    task = next(m for m in snapshot.values["messages"] if getattr(m, "tool_call_id", None) == "task-1")
    assert json.loads(task.content)["outcome"] == "answered"
    assert task.artifact["verified_sources"][0]["task_tool_call_id"] == "task-1"
    ui = next(item for item in snapshot.values["ui"] if item["name"] == "sources")
    assert ui["props"]["sourceMessageId"] == "real-final"
    assert bool(ui["props"]["sources"]) is valid


@pytest.mark.asyncio
async def test_real_model_retry_keeps_call_hold_and_does_not_publish_rejected_retry_output():
    import httpx
    from langchain_core.runnables.config import ensure_config
    from app.agent.params.middleware.retry import create_model_retry_middleware
    from tests.fixtures.knowledge_subagent_agent import DeterministicChildModel, SyntheticSearchClient
    class Retried(Model):
        attempts: list = Field(default_factory=list)
        transient_failures: list[int] = Field(default_factory=lambda: [0])
        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            self.attempts.append((self.disable_streaming, list(ensure_config().get("tags", []))))
            if self.cursor[0] == 1 and not self.transient_failures[0]:
                self.transient_failures[0] += 1
                raise httpx.ReadTimeout("synthetic timeout")
            return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
    child = definition.create_knowledge_researcher(model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(), model=DeterministicChildModel(), client=SyntheticSearchClient())
    model = Retried(responses=[AIMessage(content="委派", tool_calls=[{
        "id": "task-retry", "name": "task", "args": {"subagent_type": child["name"], "description": "question"}}]),
        AIMessage(content=PROBE)])
    graph = create_deep_agent(model=model, subagents=[child], middleware=[
        KnowledgeCitationsMiddleware(knowledge_subagent_name=child["name"]), create_model_retry_middleware()])
    observations = [event async for event in graph.astream({"messages": [HumanMessage(content="question")]},
        stream_mode=["messages", "updates", "values", "custom"], subgraphs=True)]
    assert PROBE not in json.dumps(serialized(observations), ensure_ascii=False, default=str)
    assert len(model.attempts) == 3
    assert all(disabled and "nostream" in tags for disabled, tags in model.attempts[1:])


@pytest.mark.parametrize("mode", ["stream", "wait", "protocol"])
def test_actual_server_public_channels_wait_and_history_do_not_leak_rejected_candidates(tmp_path, mode):
    import asyncio
    import httpx
    from pathlib import Path
    from langgraph_sdk import get_sync_client
    from tests.support.agent_server_process import running_agent_server

    workspace = Path(__file__).resolve().parents[2]
    (tmp_path / "application.py").write_text((workspace / "tests/fixtures/knowledge_publication_server.py").read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "langgraph.json").write_text(json.dumps({
        "dependencies": [str(workspace)], "graphs": {"agent": "./application.py:agent"},
        "env": {}, "auth": {"path": "./application.py:auth", "disable_studio_auth": True},
        "http": {"app": "./application.py:app", "middleware_order": "auth_first"},
    }), encoding="utf-8")
    with running_agent_server(tmp_path, workspace_root=workspace, extra_env={
        "PYTHONPATH": str(workspace), "E2B_API_KEY": "fixture-only",
    }) as server:
        client = get_sync_client(url=server.url, headers={"Authorization": "Bearer " + server.ui_token})
        for prompt in ("reject-root", "reject-child", "safe-result", "private-result"):
            thread = client.threads.create(metadata={"graph_id": "agent", "workspace_id": str(uuid4()), "workspace_binding_version": 1})
            tid = thread["thread_id"]
            input_ = {"messages": [{"role": "user", "content": prompt}]}
            observations = []
            if mode == "wait":
                observations.append(client.runs.wait(tid, "agent", input=input_))
            elif mode == "stream":
                observations.extend(chunk.data for chunk in client.runs.stream(tid, "agent", input=input_,
                    stream_mode=["messages-tuple", "updates", "values", "custom"], stream_subgraphs=True))
            else:
                async def collect_protocol():
                    ready, sources_seen = asyncio.Event(), asyncio.Event()
                    async with httpx.AsyncClient(base_url=server.url, headers={"Authorization": "Bearer " + server.ui_token}, timeout=15) as http:
                        async def listen():
                            async with http.stream("POST", f"/threads/{tid}/stream/events", json={
                                "channels": ["values", "updates", "checkpoints", "messages", "tools", "custom", "lifecycle", "tasks"],
                            }) as response:
                                assert response.status_code == 200
                                ready.set()
                                async for line in response.aiter_lines():
                                    if line.startswith("data:"):
                                        observations.append(line)
                                        if "sources" in line:
                                            sources_seen.set()
                        listener = asyncio.create_task(listen())
                        try:
                            await asyncio.wait_for(ready.wait(), 5)
                            response = await http.post(f"/threads/{tid}/commands", json={"id": 1, "method": "run.start",
                                "params": {"assistant_id": "agent", "input": input_}})
                            started = response.json()
                            assert started["type"] == "success", started
                            await asyncio.to_thread(client.runs.join, tid, started["result"]["run_id"])
                            await asyncio.wait_for(sources_seen.wait(), 5)
                            await asyncio.sleep(0.1)
                        finally:
                            listener.cancel()
                            try:
                                await listener
                            except asyncio.CancelledError:
                                pass
                asyncio.run(collect_protocol())
            state = client.threads.get_state(tid)["values"]
            observations.extend([state, client.threads.get_history(tid, limit=50)])
            public = json.dumps(observations, ensure_ascii=False, default=str)
            assert PROBE not in public
            import base64
            assert base64.b64encode(b"\x89PNG\r\n\x1a\nPRIVATE_SERVER_VISUAL").decode() not in public
            assert "dataBase64" not in public
            if prompt == "private-result":
                assert "已验证私有视觉输入" in str(state["messages"][-1]["content"])
            source_ui = next(item for item in state["ui"] if item["name"] == "sources")
            task = next(message for message in state["messages"] if message.get("type") == "tool" and message.get("name") == "task")
            assert json.loads(task["content"])["outcome"] == ("failed" if prompt == "reject-child" else "answered")
            assert source_ui["props"]["sourceMessageId"] == state["messages"][-1]["id"]
            run = next(item for item in state["ui"] if item["name"] == "run_activity" and item["props"]["recordKind"] == "run")
            assert run["props"]["threadId"] == tid
            assert run["props"]["terminal"] == "complete"
            assert "message_id" not in run["metadata"]
            ai_ids = {message["id"] for message in state["messages"] if message.get("type") == "ai"}
            classifications = [item for item in state["ui"] if item["name"] == "run_activity" and item["props"]["recordKind"] == "source"]
            assert {item["props"]["sourceMessageId"] for item in classifications} == ai_ids
            assert all(item["metadata"]["message_id"] == item["props"]["sourceMessageId"] for item in classifications)
            assert classifications[-1]["props"]["classification"] == "answer"
            assert bool(source_ui["props"]["sources"]) is (prompt in {"safe-result", "private-result"})
