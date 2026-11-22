import asyncio
from uuid import uuid4

import pytest
from app.agent.params.middleware.run_activity import RunActivityMiddleware
from app.agent.params.middleware.workspace_session import WorkspaceSessionMiddleware
from app.agent.run_context import EffectiveRunContext
from langchain.agents import AgentState, create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ExtendedModelResponse
from langchain.tools import tool
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command, interrupt


def authority():
    return EffectiveRunContext(
        web_access_enabled=False,
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=1,
        permission_profile="ask_user",
        permission_profile_revision=1,
        reviewer_route="human",
    )


def config(context, run_id=None):
    return {
        "configurable": {
            "thread_id": str(context.thread_id),
            "run_id": str(run_id or context.logical_run_id),
        }
    }


def records(state, kind):
    return [
        item
        for item in state.get("ui", [])
        if item["name"] == "run_activity" and item["props"]["recordKind"] == kind
    ]


class Model(FakeMessagesListChatModel):
    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


@pytest.mark.asyncio
async def test_context_usage_tracks_latest_root_request_and_reported_total():
    from app.agent.params.middleware.context_tokens import ContextUsageMiddleware

    ctx = authority()
    cfg = {**config(ctx), "metadata": {"context.model": "openai:gpt-6-luna"}}
    model = Model(responses=[
        AIMessage(content="one", usage_metadata={"input_tokens": 123, "output_tokens": 2, "total_tokens": 125}),
        AIMessage(content="two", usage_metadata={"input_tokens": 240, "output_tokens": 2, "total_tokens": 242}),
    ])
    graph = create_agent(model=model, middleware=[ContextUsageMiddleware(ctx)], checkpointer=InMemorySaver())
    await graph.ainvoke({"messages": [HumanMessage(content="first")]}, cfg)
    await graph.ainvoke(
        {"messages": [HumanMessage(content="second")]},
        {**config(ctx, uuid4()), "metadata": cfg["metadata"]},
    )
    snapshot = (await graph.aget_state(cfg)).values["context_usage"]
    assert snapshot["threadId"] == str(ctx.thread_id)
    assert snapshot["requestSequence"] == 2
    assert (snapshot["inputTokens"], snapshot["outputTokens"], snapshot["totalTokens"]) == (240, 2, 242)
    assert snapshot["contextWindow"] == 1_050_000
    assert snapshot["compactionTriggerTokens"] == 783_700
    assert "estimated" not in snapshot


@pytest.mark.asyncio
async def test_context_compaction_recounts_actual_request_and_keeps_history():
    from deepagents.backends import StateBackend
    from deepagents.middleware.filesystem import FilesystemMiddleware
    from deepagents.middleware.summarization import create_summarization_middleware
    from app.agent.params.middleware.context_tokens import ContextUsageMiddleware
    from app.agent.params.subagents.knowledge_researcher.dependencies import KnowledgeSafeSummarization

    ctx = authority()
    backend = StateBackend()
    model = Model(profile={"max_input_tokens": 10000}, responses=[AIMessage(content="retained summary")])
    graph = create_agent(
        model=model,
        middleware=[
            RunActivityMiddleware(effective_run_context=ctx),
            FilesystemMiddleware(backend=backend, tools=["read_file"]),
            KnowledgeSafeSummarization(create_summarization_middleware(model, backend), runtime_backend=backend),
            ContextUsageMiddleware(ctx),
        ],
        checkpointer=InMemorySaver(),
    )
    history = [
        HumanMessage(content="older " * 850),
        AIMessage(content="historical " * 325),
        HumanMessage(content="current instruction"),
    ]
    result = await graph.ainvoke({"messages": history}, config(ctx))
    summaries = [entry for entry in result["ui"] if entry["name"] == "context_compaction"]
    assert len(summaries) == 1 and "retained summary" in summaries[0]["props"]["summary"]
    assert result["context_usage"]["totalTokens"] is None
    assert result["messages"][0].content == history[0].content


@pytest.mark.asyncio
async def test_start_persists_before_first_ai_and_failure_has_no_fake_message():
    ctx = authority()
    saver = InMemorySaver()
    observed = []

    class Failure(AgentMiddleware):
        async def awrap_model_call(self, request, handler):
            observed.extend(records(request.state, "run"))
            assert observed and "terminal" not in observed[0]["props"]
            raise RuntimeError("before first AI")

    graph = create_agent(
        model=Model(responses=[AIMessage(content="unused")]),
        middleware=[RunActivityMiddleware(effective_run_context=ctx), Failure()],
        checkpointer=saver,
    )
    with pytest.raises(RuntimeError, match="before first AI"):
        await graph.ainvoke(
            {"messages": [HumanMessage(content="go", id="submitted-user")]}, config(ctx)
        )
    snapshot = await graph.aget_state(config(ctx))
    assert len(records(snapshot.values, "run")) == 1
    assert (
        records(snapshot.values, "run")[0]["props"]["userMessageId"] == "submitted-user"
    )
    assert not records(snapshot.values, "source")
    assert not any(isinstance(msg, AIMessage) for msg in snapshot.values["messages"])
    assert "message_id" not in records(snapshot.values, "run")[0]["metadata"]


@pytest.mark.asyncio
async def test_classification_follows_real_model_response_and_original_ai_ids():
    ctx = authority()

    @tool
    def observation() -> str:
        """Return a public observation."""
        return "public observation"

    graph = create_agent(
        model=Model(
            responses=[
                AIMessage(
                    content="process",
                    id="process-id",
                    tool_calls=[{"name": "observation", "id": "call", "args": {}}],
                ),
                AIMessage(content="final", id="final-id"),
            ]
        ),
        tools=[observation],
        middleware=[RunActivityMiddleware(effective_run_context=ctx)],
    )
    state = await graph.ainvoke({"messages": [HumanMessage(content="go")]}, config(ctx))
    sources = records(state, "source")
    assert [
        (item["props"]["sourceMessageId"], item["props"]["classification"])
        for item in sources
    ] == [("process-id", "commentary"), ("final-id", "answer")]
    assert all(
        item["metadata"]["message_id"] == item["props"]["sourceMessageId"]
        for item in sources
    )
    assert all("content" not in item["props"] for item in sources)
    assert records(state, "run")[0]["props"]["terminal"] == "complete"


@pytest.mark.asyncio
async def test_resume_keeps_logical_start_and_changes_transport_id():
    ctx = authority()

    @tool
    def approval() -> str:
        """Ask before proceeding."""
        interrupt("permit")
        return "approved"

    graph = create_agent(
        model=Model(
            responses=[
                AIMessage(
                    content="process",
                    tool_calls=[{"name": "approval", "id": "approve", "args": {}}],
                ),
                AIMessage(content="done"),
            ]
        ),
        tools=[approval],
        middleware=[RunActivityMiddleware(effective_run_context=ctx)],
        checkpointer=InMemorySaver(),
    )
    paused = await graph.ainvoke(
        {"messages": [HumanMessage(content="go")]}, config(ctx)
    )
    before = records(paused, "run")[0]
    assert "terminal" not in before["props"]
    transport = uuid4()
    done = await graph.ainvoke(Command(resume=True), config(ctx, transport))
    after = records(done, "run")[0]
    assert after["id"] == before["id"]
    assert after["props"]["startedAt"] == before["props"]["startedAt"]
    assert after["props"]["logicalRunId"] == str(ctx.logical_run_id)
    assert after["props"]["transportRunId"] == str(transport)
    assert after["props"]["terminal"] == "complete"


@pytest.mark.asyncio
@pytest.mark.parametrize("fail_finalization", [False, True])
async def test_terminal_follows_workspace_finalization(fail_finalization):
    ctx = authority()
    events = []

    class Session:
        async def finish_if_started(self, **kwargs):
            events.append("finish")

        async def finalize_pending_draft(self):
            events.append("finalize")
            if fail_finalization:
                raise RuntimeError("finalization failed")

    graph = create_agent(
        model=Model(responses=[AIMessage(content="done")]),
        middleware=[
            RunActivityMiddleware(effective_run_context=ctx),
            WorkspaceSessionMiddleware(Session(), ctx),
        ],
        checkpointer=InMemorySaver(),
    )
    if fail_finalization:
        with pytest.raises(RuntimeError, match="finalization failed"):
            await graph.ainvoke({"messages": [HumanMessage(content="go")]}, config(ctx))
        state = (await graph.aget_state(config(ctx))).values
        assert "terminal" not in records(state, "run")[0]["props"]
    else:
        stream = [
            item
            async for item in graph.astream(
                {"messages": [HumanMessage(content="go")]},
                config(ctx),
                stream_mode="custom",
            )
        ]
        terminal = next(
            item
            for item in stream
            if item.get("name") == "run_activity"
            and item["props"].get("terminal") == "complete"
        )
        assert terminal["props"]["terminalAt"] >= terminal["props"]["startedAt"]
    assert events == ["finish", "finalize"]


@pytest.mark.asyncio
async def test_cancellation_does_not_persist_invented_terminal():
    ctx = authority()
    started = asyncio.Event()

    class Block(AgentMiddleware):
        async def awrap_model_call(self, request, handler):
            started.set()
            await asyncio.Event().wait()

    graph = create_agent(
        model=Model(responses=[AIMessage(content="unused")]),
        middleware=[RunActivityMiddleware(effective_run_context=ctx), Block()],
        checkpointer=InMemorySaver(),
    )
    task = asyncio.create_task(
        graph.ainvoke({"messages": [HumanMessage(content="go")]}, config(ctx))
    )
    await asyncio.wait_for(started.wait(), 3)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    snapshot = await graph.aget_state(config(ctx))
    assert "terminal" not in records(snapshot.values, "run")[0]["props"]


@pytest.mark.asyncio
async def test_no_authority_means_no_fabricated_activity():
    graph = create_agent(
        model=Model(responses=[AIMessage(content="done")]),
        middleware=[RunActivityMiddleware(effective_run_context=None)],
    )
    state = await graph.ainvoke({"messages": [HumanMessage(content="go")]})
    assert not records(state, "run") and not records(state, "source")


@pytest.mark.asyncio
async def test_extended_response_preserves_approval_update_without_guessing_attention():
    ctx = authority()

    class PendingState(AgentState):
        pending_permission_actions: list[dict]

    class Pending(AgentMiddleware):
        state_schema = PendingState

        async def awrap_model_call(self, request, handler):
            return ExtendedModelResponse(
                model_response=await handler(request),
                command=Command(
                    update={"pending_permission_actions": [{"id": "real-pending"}]}
                ),
            )

    graph = create_agent(
        model=Model(responses=[AIMessage(content="permission")]),
        middleware=[RunActivityMiddleware(effective_run_context=ctx), Pending()],
    )
    state = await graph.ainvoke({"messages": [HumanMessage(content="go")]}, config(ctx))
    assert state["pending_permission_actions"] == [{"id": "real-pending"}]
    assert records(state, "source")[0]["props"]["classification"] == "answer"


@pytest.mark.asyncio
async def test_fork_has_its_own_logical_identity_and_checkpoint_origin():
    first = authority()
    fork = first.model_copy(update={"logical_run_id": uuid4()})
    saver = InMemorySaver()
    one = create_agent(
        model=Model(responses=[AIMessage(content="first")]),
        middleware=[RunActivityMiddleware(effective_run_context=first)],
        checkpointer=saver,
    )
    state = await one.ainvoke(
        {"messages": [HumanMessage(content="one")]}, config(first)
    )
    old = records(state, "run")[0]
    checkpoint = (await one.aget_state(config(first))).config["configurable"][
        "checkpoint_id"
    ]
    two = create_agent(
        model=Model(responses=[AIMessage(content="fork")]),
        middleware=[RunActivityMiddleware(effective_run_context=fork)],
        checkpointer=saver,
    )
    fork_config = config(fork)
    fork_config["configurable"]["checkpoint_id"] = checkpoint
    state = await two.ainvoke({"messages": [HumanMessage(content="two")]}, fork_config)
    summaries = records(state, "run")
    assert len(summaries) == 2
    assert summaries[0] == old
    assert summaries[1]["props"]["logicalRunId"] == str(fork.logical_run_id)
    admission = summaries[1]["props"]["branchCheckpointId"]
    history = [item async for item in two.aget_state_history(config(fork))]
    assert admission in {
        item.config["configurable"]["checkpoint_id"] for item in history
    }
    assert admission != summaries[0]["props"]["branchCheckpointId"]


@pytest.mark.asyncio
async def test_inherited_fork_middleware_cannot_publish_root_activity_from_child_scope():
    from deepagents import create_deep_agent

    ctx = authority()
    model = Model(
        responses=[
            AIMessage(
                content="delegate",
                tool_calls=[
                    {
                        "name": "task",
                        "id": "fork-task",
                        "args": {
                            "subagent_type": "inspector",
                            "description": "inspect",
                        },
                    }
                ],
            ),
            AIMessage(content="done"),
        ]
    )
    graph = create_deep_agent(
        model=model,
        subagents=[
            {
                "name": "inspector",
                "description": "read-only synthetic inspector",
                "mode": "fork",
                "tools": [],
                "model": Model(responses=[AIMessage(content="child observation")]),
            }
        ],
        middleware=[RunActivityMiddleware(effective_run_context=ctx)],
        checkpointer=InMemorySaver(),
    )
    events = [
        item
        async for item in graph.astream(
            {"messages": [HumanMessage(content="go")]},
            config(ctx),
            stream_mode=["values", "custom"],
            subgraphs=True,
        )
    ]
    state = (await graph.aget_state(config(ctx))).values
    root_ids = {
        message.id for message in state["messages"] if isinstance(message, AIMessage)
    }
    annotations = records(state, "source")
    assert {item["props"]["sourceMessageId"] for item in annotations} == root_ids
    terminal_events = [
        data
        for _namespace, mode, data in events
        if mode == "custom"
        and data.get("name") == "run_activity"
        and data["props"].get("terminal") == "complete"
    ]
    assert len(terminal_events) == 1


@pytest.mark.asyncio
async def test_parent_and_parallel_children_keep_actual_scoped_activity():
    from app.agent.params.model.environment import ModelEnvironment
    from app.agent.params.subagents.knowledge_researcher.definition import (
        create_knowledge_researcher,
    )
    from app.agent.params.subagents.knowledge_researcher.scope import (
        KnowledgeResearchContext,
    )
    from deepagents import create_deep_agent

    from tests.agent.test_subagent_concurrency import ParentModel, wave
    from tests.fixtures.knowledge_subagent_agent import (
        DeterministicChildModel,
        SyntheticAuthority,
    )

    ctx = authority()
    child = create_knowledge_researcher(
        model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(),
        model=DeterministicChildModel(),
        client=(source := SyntheticAuthority()), engine_factory=source.engine,
        effective_run_context=ctx,
    )
    graph = create_deep_agent(
        model=ParentModel(
            responses=[wave(["call-a", "call-b"]), AIMessage(content="done")]
        ),
        subagents=[child],
        middleware=[
            RunActivityMiddleware(effective_run_context=ctx),
        ],
    )
    state = await graph.ainvoke(
        {"messages": [HumanMessage(content="go", id="root-user")]}, config(ctx)
    )
    runs = records(state, "run")
    assert {r["props"].get("taskToolCallId") for r in runs} == {
        None,
        "call-a",
        "call-b",
    }
    assert len({r["id"] for r in runs}) == 3
    assert all(r["props"]["terminal"] == "complete" for r in runs)
    sources = records(state, "source")
    assert {r["props"].get("taskToolCallId") for r in sources} == {
        None,
        "call-a",
        "call-b",
    }
    assert len({r["id"] for r in sources}) == len(sources)


@pytest.mark.asyncio
async def test_task_scope_resets_after_cancel():
    from types import SimpleNamespace

    from app.agent.params.middleware.run_activity import _TASK_SCOPE

    middleware = RunActivityMiddleware(effective_run_context=authority())

    async def cancel(request):
        assert _TASK_SCOPE.get() == "actual-call"
        raise asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        await middleware.awrap_tool_call(
            SimpleNamespace(tool_call={"name": "task", "id": "actual-call"}), cancel
        )
    assert _TASK_SCOPE.get() is None
