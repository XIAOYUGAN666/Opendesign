from langchain_core.messages import HumanMessage

from tests.fixtures.workspace_preflight_agent import agent


async def test_chain_fixture_emits_checkpointable_growth_and_new_process() -> None:
    events = [event async for event in agent.astream(
        {"messages": [HumanMessage(content="验证思维链", id="chain-user")]},
        stream_mode=["updates", "messages"],
    )]
    updates = [data for kind, data in events if kind == "updates"]
    chunks = [message.content for kind, data in events if kind == "messages"
              for message, _ in [data] if message.id == "chain-candidate-growth"]
    assert "，继续" in chunks
    assert "增长。" in chunks
    names = [next(iter(update)) for update in updates]
    assert names.index("chain_prelude") < names.index("activity")
    assert names.index("complete") < names.index("chain_reply")
    assert names.index("chain_growth") < names.index("chain_tool")
    messages = {next(iter(update)): (next(iter(update.values())) or {}).get("messages", []) for update in updates}
    assert messages["chain_prelude"][0].content[0]["type"] == "reasoning"
    assert messages["chain_reply"][0].id == "chain-candidate"
    assert "继续增长" in messages["chain_growth"][0].content
    assert messages["chain_tool"][0].tool_calls[0]["id"] == "chain-call-2"
    assert messages["chain_finish"][0].tool_call_id == "chain-call-2"
    assert len(messages["chain_finish"][1].content) == 2
    assert messages["chain_final_growth"][0].content == "完整结论。"


async def test_chain_fixture_does_not_change_existing_chat_steps() -> None:
    updates = [update async for update in agent.astream(
        {"messages": [HumanMessage(content="普通聊天", id="plain-user")]},
        stream_mode="updates",
    )]
    assert [next(iter(update)) for update in updates] == [
        "fixture_start", "activity", "approval", "answer", "complete", "fault",
    ]


async def test_chat_fixture_retains_each_turn_answer_and_source_identity() -> None:
    from uuid import uuid4

    from langgraph.checkpoint.memory import InMemorySaver

    from tests.fixtures.workspace_preflight_agent import FULL_ANSWER, builder

    graph = builder.compile(checkpointer=InMemorySaver())
    thread_id = str(uuid4())
    for turn in ("first", "second"):
        result = await graph.ainvoke(
            {"messages": [HumanMessage(content=f"ordinary {turn}", id=turn)]},
            config={"configurable": {"thread_id": thread_id, "run_id": str(uuid4())}},
        )
    answers = [message for message in result["messages"] if message.content == FULL_ANSWER]
    assert len(answers) == 2
    assert len({message.id for message in answers}) == 2
    sources = [item["props"] for item in result["ui"]
               if item["name"] == "run_activity" and item["props"]["recordKind"] == "source"
               and item["props"]["classification"] == "answer"]
    assert {item["sourceMessageId"] for item in sources} == {message.id for message in answers}
    assert len({item["logicalRunId"] for item in sources}) == 2


async def test_new_chat_does_not_complete_an_unfinished_fixture_run() -> None:
    from uuid import uuid4

    from langgraph.checkpoint.memory import InMemorySaver

    from tests.fixtures.workspace_preflight_agent import builder

    graph = builder.compile(checkpointer=InMemorySaver())
    thread_id, first_run, second_run = (str(uuid4()) for _ in range(3))
    await graph.ainvoke(
        {"messages": [HumanMessage(content="ordinary first", id="first")]},
        config={"configurable": {"thread_id": thread_id, "run_id": first_run}},
        interrupt_after=["answer"],
    )
    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="ordinary second", id="second")]},
        config={"configurable": {"thread_id": thread_id, "run_id": second_run}},
    )
    runs = {item["props"]["logicalRunId"]: item["props"] for item in result["ui"]
            if item["name"] == "run_activity" and item["props"]["recordKind"] == "run"}
    assert set(runs) == {first_run, second_run}
    assert "terminal" not in runs[first_run]
    assert runs[second_run]["terminal"] == "complete"
