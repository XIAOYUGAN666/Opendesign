from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, ToolMessage
import json
import pytest
from langchain_core.callbacks import AsyncCallbackHandler

from tests.fixtures.knowledge_subagent_agent import agent


async def test_fixture_streams_native_task_and_inspector_tool_chunks():
    chunks = [message async for _, (message, _) in agent.astream(
        {"messages": [HumanMessage(content="通用检查任务")]},
        stream_mode="messages", subgraphs=True,
    )]
    for name, args in (
        ("task", {"description": "通用检查任务", "subagent_type": "inspector"}),
        ("inspect_material", {"material": "合成木材"}),
    ):
        calls = [call for message in chunks if isinstance(message, AIMessageChunk)
                 for call in message.tool_calls if call["name"] == name]
        assert len(calls) == 1, f"the fixture must exercise real model chunks for {name}"
        assert calls[0]["args"] == args
        assert any(isinstance(message, ToolMessage) and message.tool_call_id == calls[0]["id"]
                   for message in chunks)


def test_server_child_tool_returns_are_real_protocol_messages(tmp_path):
    import asyncio
    from pathlib import Path
    from uuid import uuid4
    import httpx
    from langgraph_sdk import get_sync_client
    from tests.support.agent_server_process import running_agent_server

    workspace = Path(__file__).resolve().parents[2]
    (tmp_path / "application.py").write_text(
        "from tests.fixtures.knowledge_publication_server import auth, app\n"
        "from tests.fixtures.knowledge_subagent_agent import server_agent as agent\n", encoding="utf-8")
    (tmp_path / "langgraph.json").write_text(json.dumps({
        "dependencies": [str(workspace)], "graphs": {"agent": "./application.py:agent"}, "env": {},
        "auth": {"path": "./application.py:auth", "disable_studio_auth": True},
        "http": {"app": "./application.py:app", "middleware_order": "auth_first"},
    }), encoding="utf-8")
    with running_agent_server(tmp_path, workspace_root=workspace, extra_env={"E2B_API_KEY": "fixture-only"}) as server:
        client = get_sync_client(url=server.url, headers={"Authorization": "Bearer " + server.ui_token})
        for prompt, name, args, status, text in (
            ("知识库失败", "search_knowledge", {"query": "知识库失败"}, "error", "暂不提供结论"),
            ("通用检查任务", "inspect_material", {"material": "合成木材"}, "success", "状态正常"),
        ):
            thread = client.threads.create(metadata={"graph_id": "agent", "workspace_id": str(uuid4()), "workspace_binding_version": 1})
            tid = thread["thread_id"]

            async def collect():
                events, ready, returned = [], asyncio.Event(), asyncio.Event()
                paired_calls, finished_calls = set(), set()
                async with httpx.AsyncClient(base_url=server.url, headers={"Authorization": "Bearer " + server.ui_token}, timeout=15) as http:
                    async def listen():
                        async with http.stream("POST", f"/threads/{tid}/stream/events", json={
                            "channels": ["values", "messages", "tools", "tasks", "lifecycle"], "depth": 10,
                        }) as response:
                            assert response.status_code == 200
                            ready.set()
                            async for line in response.aiter_lines():
                                if line.startswith("data:"):
                                    event = json.loads(line[5:])
                                    events.append(event)
                                    params = event.get("params", {})
                                    data = params.get("data", {})
                                    if event.get("method") == "values" and params.get("namespace"):
                                        messages = data.get("messages", [])
                                        calls = {call["id"] for message in messages
                                                 for call in message.get("tool_calls", [])
                                                 if call["name"] == name}
                                        paired_calls.update(message["tool_call_id"] for message in messages
                                                            if message.get("tool_call_id") in calls)
                                    if event.get("method") == "tools" and data.get("event") == "tool-finished":
                                        finished_calls.add(data["tool_call_id"])
                                    # A tool event may precede its child values snapshot.
                                    # Keep listening until both actual protocol records arrive.
                                    if paired_calls & finished_calls:
                                        returned.set()
                    listener = asyncio.create_task(listen())
                    try:
                        await asyncio.wait_for(ready.wait(), 5)
                        response = await http.post(f"/threads/{tid}/commands", json={"id": 1, "method": "run.start", "params": {
                            "assistant_id": "agent", "input": {"messages": [{"role": "user", "content": prompt}]},
                        }})
                        started = response.json()
                        assert started["type"] == "success", started
                        await asyncio.to_thread(client.runs.join, tid, started["result"]["run_id"])
                        await asyncio.wait_for(returned.wait(), 5)
                    finally:
                        listener.cancel()
                        try:
                            await listener
                        except asyncio.CancelledError:
                            pass
                return events

            events = asyncio.run(collect())
            (tmp_path / f"{name}-protocol.json").write_text(json.dumps(events, ensure_ascii=False), encoding="utf-8")
            child_values = [e["params"]["data"] for e in events if e.get("method") == "values" and e["params"].get("namespace")]
            messages = child_values[-1]["messages"]
            call = next(call for message in messages for call in message.get("tool_calls", []) if call["name"] == name)
            assert call["args"] == args
            result = next(message for message in messages if message.get("tool_call_id") == call["id"])
            assert result["status"] == status and text in result["content"]
            starts = [e["params"] for e in events if e.get("method") == "tools"
                      and e["params"]["data"].get("event") == "tool-started"
                      and e["params"]["data"].get("tool_call_id") == call["id"]]
            finishes = [e["params"] for e in events if e.get("method") == "tools"
                        and e["params"]["data"].get("event") == "tool-finished"
                        and e["params"]["data"].get("tool_call_id") == call["id"]]
            assert len(starts) == len(finishes) == 1
            assert starts[0]["data"]["input"] == args
            assert starts[0]["namespace"] == finishes[0]["namespace"]
            # Protocol values may omit empty additional_kwargs/response_metadata;
            # compare the actual tool identity, safe result, and error semantics.
            output = finishes[0]["data"]["output"]
            for field in ("tool_call_id", "name", "content", "status", "artifact"):
                assert output.get(field) == result.get(field)
            root = client.threads.get_state(tid)["values"]["messages"]
            parent_call = next(call for message in root for call in message.get("tool_calls", []) if call["name"] == "task")
            parent_return = next(message for message in root if message.get("tool_call_id") == parent_call["id"])
            assert parent_return["status"] == status


@pytest.mark.parametrize("prompt, tool_name, args, status, result_text", [
    ("知识库失败", "search_knowledge", {"query": "知识库失败"}, "error", "暂不提供结论"),
    ("通用检查任务", "inspect_material", {"material": "合成木材"}, "success", "状态正常"),
])
async def test_child_tool_stream_return_matches_child_state_and_parent_task(
    prompt, tool_name, args, status, result_text,
) -> None:
    class ToolReturns(AsyncCallbackHandler):
        def __init__(self):
            self.messages = []

        async def on_tool_end(self, output, **kwargs):
            if isinstance(output, ToolMessage):
                self.messages.append(output)

    returns = ToolReturns()
    snapshots = [item async for item in agent.astream(
        {"messages": [HumanMessage(content=prompt)]},
        config={"callbacks": [returns]},
        stream_mode=["updates", "values"], subgraphs=True,
    )]
    child = [value for namespace, mode, value in snapshots if namespace and mode == "values"][-1]
    call = next(call for message in child["messages"] if isinstance(message, AIMessage)
                for call in message.tool_calls if call["name"] == tool_name)
    assert call["args"] == args
    state_return = next(message for message in child["messages"] if isinstance(message, ToolMessage)
                        and message.tool_call_id == call["id"])
    assert state_return.status == status
    assert result_text in state_return.content
    streamed = [message for message in returns.messages if message.tool_call_id == call["id"]]
    assert len(streamed) == 1, "the real child tool must emit its matching return before leaving the tool boundary"
    assert streamed[0].content == state_return.content
    assert streamed[0].status == state_return.status
    parent = [value for namespace, mode, value in snapshots if not namespace and mode == "values"][-1]
    task_call = next(call for message in parent["messages"] if isinstance(message, AIMessage)
                     for call in message.tool_calls if call["name"] == "task")
    task_return = next(message for message in parent["messages"] if isinstance(message, ToolMessage)
                       and message.tool_call_id == task_call["id"])
    assert task_return.status == status


async def test_fixture_uses_real_deepagents_task_and_child_namespace() -> None:
    result = await agent.ainvoke({"messages": [HumanMessage(content="知识库成功", id="user-1")]})
    assert any(
        call.get("name") == "task" and call.get("args", {}).get("subagent_type") == "knowledge-researcher"
        for message in result["messages"] for call in getattr(message, "tool_calls", ())
    )
    assert any(isinstance(message, ToolMessage) and message.name == "task" for message in result["messages"])
    assert json.loads(next(m.content for m in result["messages"] if isinstance(m, ToolMessage)))["cited_source_ids"][0] in str(result["messages"][-1].content)
    assert any(item.get("name") == "sources" for item in result.get("ui", ()))


async def test_fixture_stream_exposes_real_child_namespace_and_search_tool() -> None:
    updates = [
        update async for update in agent.astream(
            {"messages": [HumanMessage(content="知识库成功", id="user-2")]},
            stream_mode=["updates", "values"], subgraphs=True,
        )
    ]
    assert any(
        namespace and namespace[0].startswith("tools:") and mode == "updates" and "model" in update
        for namespace, mode, update in updates
    )
    child_values = [update for namespace, mode, update in updates if namespace and mode == "values"]
    messages = child_values[-1]["messages"]
    calls = {call["id"]: call for message in messages if isinstance(message, AIMessage)
             for call in message.tool_calls}
    search = next(call for call in calls.values() if call["name"] == "search_knowledge")
    assert search["args"] == {"query": "知识库成功"}
    search_return = next(message for message in messages if isinstance(message, ToolMessage)
                         and message.tool_call_id == search["id"])
    assert "合成跨度为 12 米" in search_return.content
    draft = next(call for call in calls.values() if call["name"] == "KnowledgeResearchDraft")
    assert draft["args"]["cited_source_ids"]
    assert any(isinstance(message, ToolMessage) and message.tool_call_id == draft["id"]
               and "validated" in message.content for message in messages)


async def test_fixture_emits_partial_and_no_evidence_terminal_contracts() -> None:
    for prompt, expected in (("知识库部分", "answered"), ("知识库无证据", "no_evidence")):
        result = await agent.ainvoke({"messages": [HumanMessage(content=prompt, id=f"user-{expected}")]})
        task = next(
            message for message in result["messages"]
            if isinstance(message, ToolMessage) and message.name == "task"
        )
        assert json.loads(str(task.content))["outcome"] == expected
        if expected == "no_evidence":
            assert result["messages"][-1].content == "知识库中未找到可引用的证据，无法给出可靠结论。"
        else:
            assert "合成图片证据缺失" in str(result["messages"][-1].content)


async def test_fixture_transport_failure_terminates_with_safe_parent_failure() -> None:
    result = await agent.ainvoke({"messages": [HumanMessage(content="知识库失败", id="user-failed")]})
    assert result["messages"][-1].content == "无法验证知识库引用，暂不提供结论。"
    assert all(not item["props"]["sources"] for item in result.get("ui", ()))


async def test_fixture_separate_runs_get_distinct_snapshots_without_changing_prior_result() -> None:
    first = await agent.ainvoke({"messages": [HumanMessage(content="知识库成功", id="regen-first")]})
    second = await agent.ainvoke({"messages": [HumanMessage(content="知识库成功", id="regen-second")]})
    def task_snapshot(result: dict) -> str:
        task = next(message for message in result["messages"] if isinstance(message, ToolMessage) and message.name == "task")
        return json.loads(str(task.content))["sources"][0]["snapshot_id"]
    assert task_snapshot(first) != task_snapshot(second)
    assert "合成跨度为 12 米" in first["messages"][-1].text
    assert "合成跨度为 12 米" in second["messages"][-1].text


async def test_fixture_invented_parent_citation_fails_closed() -> None:
    result = await agent.ainvoke({"messages": [HumanMessage(content="知识库错误引用", id="invalid-parent")]})
    assert result["messages"][-1].content == "无法验证知识库引用，暂不提供结论。"
    assert all(not item["props"]["sources"] for item in result.get("ui", ()))


async def test_fixture_twelve_evidence_records_are_all_resolvable() -> None:
    result = await agent.ainvoke({"messages": [HumanMessage(content="知识库多证据", id="many-evidence")]})
    task = next(message for message in result["messages"] if isinstance(message, ToolMessage) and message.name == "task")
    body = json.loads(str(task.content))
    assert len(body["sources"]) == 12
    assert body["cited_source_ids"] == [item["source_id"] for item in body["sources"]]
    ui = next(item for item in result["ui"] if item["name"] == "sources")
    assert len(ui["props"]["sources"]) == 12

async def test_fixture_nonknowledge_child_uses_the_same_standard_task_route():
    result = await agent.ainvoke({"messages": [HumanMessage(content="通用检查任务")]})
    parent = next(m for m in result["messages"] if getattr(m, "tool_calls", None))
    assert parent.tool_calls[0]["args"]["subagent_type"] == "inspector"
    task = next(m for m in result["messages"] if isinstance(m, ToolMessage))
    assert "通用检查已完成" in str(task.content)
