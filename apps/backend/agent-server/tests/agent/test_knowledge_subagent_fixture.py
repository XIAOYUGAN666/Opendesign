from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
import json

from tests.fixtures.knowledge_subagent_agent import agent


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
