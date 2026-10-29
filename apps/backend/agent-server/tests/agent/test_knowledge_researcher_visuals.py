"""Pinned transport characterization before enabling private visual delivery."""

import asyncio
import base64
import time
from types import SimpleNamespace
from uuid import UUID

import pytest
from app.agent.params.subagents.knowledge_researcher.middleware import (
    KnowledgeDeadlineMiddleware,
    create_knowledge_middleware,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeSearchArtifact,
    KnowledgeSearchResponse,
    SafeEvidence,
    VisualPart,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
)
from app.agent.params.subagents.knowledge_researcher.tools import (
    create_search_knowledge_tool,
)
from app.agent.params.subagents.knowledge_researcher.visuals import (
    KnowledgeVisualScopeMiddleware,
    private_visual_session,
)
from app.agent.params.subagents.knowledge_researcher.visuals import (
    visual_cache as cache,
)
from deepagents import create_deep_agent
from langchain.agents import create_agent
from langchain.agents.middleware.types import ModelResponse
from langchain.tools import ToolRuntime
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langsmith.run_helpers import get_tracing_context

from tests.fixtures.knowledge_subagent_agent import (
    DeterministicChildModel,
    DeterministicParentModel,
)


def safe_image(key):
    return SafeEvidence(
        evidence_key=key,
        knowledge_base_id=UUID(int=1),
        knowledge_base_name="KB",
        document_id=UUID(int=2),
        document_name="Image",
        version_id=UUID(int=3),
        point_id=UUID(int=4),
        point_kind="image",
        excerpt="image",
        has_visual=True,
        mime_type="image/png",
    )


def test_private_visual_bytes_require_the_registered_business_scope():
    assert cache._current.get() is None
    with pytest.raises(ValueError, match="private visual scope unavailable"):
        cache.put(
            "unscoped",
            (
                VisualPart(
                    evidence_key="private",
                    mime_type="image/png",
                    data_base64=base64.b64encode(
                        b"\x89PNG\r\n\x1a\nPRIVATE_SCOPE"
                    ).decode(),
                ),
            ),
        )


@pytest.mark.asyncio
async def test_visual_bytes_exist_only_in_the_activated_invocation_cache() -> None:
    png = b"\x89PNG\r\n\x1a\nPRIVATE_VISUAL_SENTINEL"
    encoded = base64.b64encode(png).decode("ascii")

    class VisualClient:
        async def search(self, **_kwargs):
            return KnowledgeSearchResponse.model_validate(
                {
                    "status": "success",
                    "snapshotId": "a" * 64,
                    "resolvedKnowledgeBaseIds": [str(UUID(int=1))],
                    "evidence": [
                        {
                            "evidenceKey": "visual-key",
                            "knowledgeBaseId": str(UUID(int=1)),
                            "knowledgeBaseName": "synthetic",
                            "documentId": str(UUID(int=2)),
                            "documentName": "synthetic.png",
                            "versionId": str(UUID(int=3)),
                            "pointId": str(UUID(int=4)),
                            "pointKind": "image",
                            "excerpt": "caption",
                            "hasVisual": True,
                            "mimeType": "image/png",
                        }
                    ],
                    "visualParts": [
                        {
                            "evidenceKey": "visual-key",
                            "mimeType": "image/png",
                            "dataBase64": encoded,
                        }
                    ],
                    "limitations": [],
                    "diagnostics": {
                        "candidateCount": 1,
                        "returnedCount": 1,
                        "snapshotAttemptCount": 1,
                    },
                }
            )

    tool = create_search_knowledge_tool(
        client=VisualClient(), context=KnowledgeResearchContext()
    )
    token = cache.activate()
    try:
        runtime = ToolRuntime(
            state={"messages": []},
            context=None,
            config={},
            stream_writer=lambda _: None,
            tool_call_id="visual-call",
            store=None,
        )
        message = await tool.ainvoke(
            {
                "name": "search_knowledge",
                "args": {"query": "figure", "runtime": runtime},
                "id": "visual-call",
                "type": "tool_call",
            }
        )
        assert encoded not in str(message)
        assert cache.peek("visual-call")[0].data_base64 == encoded
        assert encoded not in repr(cache)
    finally:
        cache.deactivate(token)


@pytest.mark.asyncio
async def test_actual_child_model_sees_image_once_but_returned_state_stays_text_only() -> (
    None
):
    encoded = base64.b64encode(b"\x89PNG\r\n\x1a\nPRIVATE_GRAPH_VISUAL").decode("ascii")

    class VisualClient:
        async def search(self, **_kwargs):
            return KnowledgeSearchResponse.model_validate(
                {
                    "status": "success",
                    "snapshotId": "a" * 64,
                    "resolvedKnowledgeBaseIds": [str(UUID(int=1))],
                    "evidence": [
                        {
                            "evidenceKey": "visual-key",
                            "knowledgeBaseId": str(UUID(int=1)),
                            "knowledgeBaseName": "synthetic",
                            "documentId": str(UUID(int=2)),
                            "documentName": "synthetic.png",
                            "versionId": str(UUID(int=3)),
                            "pointId": str(UUID(int=4)),
                            "pointKind": "image",
                            "excerpt": "caption",
                            "hasVisual": True,
                            "mimeType": "image/png",
                        }
                    ],
                    "visualParts": [
                        {
                            "evidenceKey": "visual-key",
                            "mimeType": "image/png",
                            "dataBase64": encoded,
                        }
                    ],
                    "limitations": [],
                    "diagnostics": {
                        "candidateCount": 1,
                        "returnedCount": 1,
                        "snapshotAttemptCount": 1,
                    },
                }
            )

    seen_images: list[str] = []

    class SpyModel(DeterministicChildModel):
        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            for message in messages:
                if isinstance(message, HumanMessage) and isinstance(
                    message.content, list
                ):
                    seen_images.append(str(message.content))
            response = super()._generate(
                messages, stop=stop, run_manager=run_manager, **kwargs
            )
            if seen_images and not response.generations[0].message.tool_calls:
                response.generations[0].message.content = "合成图片的标记已被看见。"
            return response

    tool = create_search_knowledge_tool(
        client=VisualClient(), context=KnowledgeResearchContext()
    )
    saver = InMemorySaver()
    child_graph = create_agent(
        model=SpyModel(),
        tools=[tool],
        middleware=create_knowledge_middleware(),
        checkpointer=saver,
    )
    spans: list[str] = []

    class SpanCapture(BaseCallbackHandler):
        def on_chat_model_start(self, serialized, messages, **kwargs):
            spans.append(str(messages))

        def on_chain_end(self, outputs, **kwargs):
            spans.append(str(outputs))

    with private_visual_session():
        result = await child_graph.ainvoke(
            {"messages": [HumanMessage(content="图中的跨度？")]},
            config={
                "callbacks": [SpanCapture()],
                "configurable": {"thread_id": "visual-child-test"},
            },
        )
    assert len(seen_images) == 1
    assert encoded in seen_images[0]
    assert "structured_response" not in result
    assert "图片" in result["messages"][-1].content
    assert encoded not in str(result)
    assert encoded not in "\n".join(spans)
    checkpoint = saver.get_tuple({"configurable": {"thread_id": "visual-child-test"}})
    assert checkpoint is not None
    assert encoded not in str(checkpoint.checkpoint)
    assert encoded not in str(saver.storage)
    assert not cache._by_tool_call
    parent = create_deep_agent(
        model=DeterministicParentModel(),
        subagents=[
            {
                "name": "knowledge-researcher",
                "description": "synthetic visual child",
                "runnable": child_graph,
            }
        ],
        middleware=[
            KnowledgeVisualScopeMiddleware(
                knowledge_subagent_name="knowledge-researcher"
            )
        ],
    )
    updates = [
        item
        async for item in parent.astream(
            {"messages": [HumanMessage(content="知识库成功", id="visual-parent")]},
            stream_mode="updates",
            subgraphs=True,
            config={
                "callbacks": [SpanCapture()],
                "configurable": {"thread_id": "visual-parent-test"},
            },
        )
    ]
    assert len(seen_images) == 2
    assert encoded not in str(updates)
    assert encoded not in "\n".join(spans)
    assert any(
        ns and ns[0].startswith("tools:") and "model" in update
        for ns, update in updates
    )


@pytest.mark.asyncio
async def test_next_model_request_gets_private_image_copy_without_checkpoint_mutation() -> (
    None
):
    _ = create_search_knowledge_tool(
        client=object(), context=KnowledgeResearchContext()
    )
    encoded = base64.b64encode(b"\x89PNG\r\n\x1a\nPRIVATE_NEXT_MODEL").decode("ascii")
    part = VisualPart(
        evidence_key="visual-key", mime_type="image/png", data_base64=encoded
    )
    token = cache.activate()
    evidence = SafeEvidence(
        evidence_key="visual-key",
        knowledge_base_id=UUID(int=1),
        knowledge_base_name="synthetic",
        document_id=UUID(int=2),
        document_name="synthetic.png",
        version_id=UUID(int=3),
        point_id=UUID(int=4),
        point_kind="image",
        excerpt="caption",
        has_visual=True,
        mime_type="image/png",
    )
    cache.put("visual-call", (part,), evidence=(evidence,))
    original = [
        HumanMessage(content="question"),
        ToolMessage(
            content="[E1] safe caption",
            name="search_knowledge",
            tool_call_id="visual-call",
            artifact=KnowledgeSearchArtifact(snapshot_id="a" * 64).model_dump(
                mode="json"
            ),
        ),
    ]

    def override(**kwargs):
        return SimpleNamespace(messages=kwargs["messages"])

    request = SimpleNamespace(
        state={"knowledge_deadline": time.time() + 180},
        messages=original,
        override=override,
    )
    seen = []

    async def handler(copy):
        seen.append((copy.messages, get_tracing_context().get("enabled")))
        return AIMessage(content="safe")

    try:
        await KnowledgeDeadlineMiddleware().awrap_model_call(request, handler)
        assert len(seen) == 1
        assert seen[0][1] is False
        assert len(original) == 2 and encoded not in str(original)
        assert encoded in str(seen[0][0][0].content)
        assert isinstance(seen[0][0][-1], ToolMessage)
        assert not cache.peek("visual-call")
    finally:
        cache.deactivate(token)


@pytest.mark.asyncio
async def test_model_exception_and_cancellation_clear_queued_images(caplog) -> None:
    _ = create_search_knowledge_tool(
        client=object(), context=KnowledgeResearchContext()
    )
    part = VisualPart(
        evidence_key="key1",
        mime_type="image/png",
        data_base64=base64.b64encode(b"\x89PNG\r\n\x1a\nPRIVATE_FAILURE").decode(
            "ascii"
        ),
    )
    evidence = SafeEvidence(
        evidence_key="key1",
        knowledge_base_id=UUID(int=1),
        knowledge_base_name="KB",
        document_id=UUID(int=2),
        document_name="Doc",
        version_id=UUID(int=3),
        point_id=UUID(int=4),
        point_kind="image",
        excerpt="caption",
        has_visual=True,
        mime_type="image/png",
    )
    messages = [
        HumanMessage(content="question"),
        ToolMessage(
            content="safe",
            name="search_knowledge",
            tool_call_id="visual-fail",
            artifact=KnowledgeSearchArtifact(snapshot_id="a" * 64).model_dump(
                mode="json"
            ),
        ),
    ]
    request = SimpleNamespace(
        state={"knowledge_deadline": time.time() + 180},
        messages=messages,
        override=lambda **kwargs: SimpleNamespace(messages=kwargs["messages"]),
    )

    async def fail(_request):
        raise ValueError("PRIVATE_FAILURE")

    async def cancel(_request):
        raise asyncio.CancelledError()

    for handler, cancelled in ((fail, False), (cancel, True)):
        token = cache.activate()
        try:
            cache.put("visual-fail", (part,), evidence=(evidence,))
            if cancelled:
                with pytest.raises(asyncio.CancelledError):
                    await KnowledgeDeadlineMiddleware().awrap_model_call(
                        request, handler
                    )
            else:
                with pytest.raises(ValueError):
                    await KnowledgeDeadlineMiddleware().awrap_model_call(
                        request, handler
                    )
            assert not cache.peek("visual-fail")
        finally:
            cache.deactivate(token)
    assert "PRIVATE_FAILURE" not in caplog.text


@pytest.mark.asyncio
async def test_child_model_response_drops_reasoning_and_encrypted_blocks_before_state() -> (
    None
):
    middleware = KnowledgeDeadlineMiddleware()
    request = SimpleNamespace(
        state={"knowledge_deadline": time.time() + 180},
        messages=[HumanMessage(content="question")],
    )

    async def handler(_request):
        return ModelResponse(
            result=[
                AIMessage(
                    content=[
                        {
                            "type": "reasoning",
                            "encrypted_content": "PRIVATE_REASONING_BYTES",
                        },
                        {"type": "text", "text": "safe answer [E1]"},
                    ],
                    additional_kwargs={"reasoning": "PRIVATE_REASONING_BYTES"},
                )
            ]
        )

    response = await middleware.awrap_model_call(request, handler)
    assert isinstance(response, ModelResponse)
    assert response.result[0].content == "safe answer [E1]"
    assert "PRIVATE_REASONING_BYTES" not in str(response)


@pytest.mark.asyncio
@pytest.mark.parametrize("exit_kind", ["error", "interrupt", "cancel"])
async def test_registered_business_tool_boundary_clears_bytes_on_control_flow(
    exit_kind,
):
    from langgraph.errors import GraphInterrupt

    sessions = []
    middleware = KnowledgeVisualScopeMiddleware(
        knowledge_subagent_name="knowledge-researcher"
    )
    request = SimpleNamespace(
        tool_call={
            "name": "task",
            "id": "actual-task",
            "args": {
                "subagent_type": "knowledge-researcher",
                "description": "private evidence",
            },
        }
    )

    async def handler(_request):
        cache.put(
            "search",
            (
                VisualPart(
                    evidence_key="key",
                    mime_type="image/png",
                    data_base64=base64.b64encode(
                        b"\x89PNG\r\n\x1a\nPRIVATE_EXIT"
                    ).decode(),
                ),
            ),
            evidence=(safe_image("key"),),
        )
        sessions.append(cache._current.get())
        if exit_kind == "cancel":
            raise asyncio.CancelledError()
        if exit_kind == "interrupt":
            raise GraphInterrupt(())
        raise RuntimeError("program defect")

    expected = {
        "cancel": asyncio.CancelledError,
        "interrupt": GraphInterrupt,
        "error": RuntimeError,
    }[exit_kind]
    with pytest.raises(expected):
        await middleware.awrap_tool_call(request, handler)
    assert cache._current.get() is None


@pytest.mark.asyncio
async def test_cancel_three_native_same_name_tasks_clears_only_actual_private_sessions():
    from uuid import uuid4

    from app.agent.params.model.environment import ModelEnvironment
    from app.agent.params.subagents.knowledge_researcher.definition import (
        create_knowledge_researcher,
    )
    from app.agent.run_config import normalize_run_config

    from tests.agent.test_subagent_concurrency import ParentModel, wave
    from tests.fixtures.knowledge_subagent_agent import SyntheticSearchClient

    started = asyncio.Event()
    sessions = []

    class Client(SyntheticSearchClient):
        async def search(self, **kwargs):
            name = kwargs["query"]
            cache.put(
                "pending",
                (
                    VisualPart(
                        evidence_key=name,
                        mime_type="image/png",
                        data_base64=base64.b64encode(
                            b"\x89PNG\r\n\x1a\n" + name.encode()
                        ).decode(),
                    ),
                ),
                evidence=(safe_image(name),),
            )
            sessions.append(cache._current.get())
            if len(sessions) == 3:
                started.set()
            await asyncio.Event().wait()

    child = create_knowledge_researcher(
        model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(),
        model=DeterministicChildModel(),
        client=Client(),
    )
    graph = create_deep_agent(
        model=ParentModel(responses=[wave(["A", "B", "C"])]),
        subagents=[child],
        middleware=[
            KnowledgeVisualScopeMiddleware(knowledge_subagent_name=child["name"])
        ],
    ).with_config(normalize_run_config(None))
    running = asyncio.create_task(
        graph.ainvoke(
            {"messages": [HumanMessage(content="go")]},
            {"configurable": {"thread_id": str(uuid4())}},
        )
    )
    try:
        await asyncio.wait_for(started.wait(), 5)
        assert len({id(session) for session in sessions}) == 3
        running.cancel()
        with pytest.raises(asyncio.CancelledError):
            await running
        assert cache._current.get() is None
    finally:
        if not running.done():
            running.cancel()
        await asyncio.gather(running, return_exceptions=True)


@pytest.mark.asyncio
async def test_cancel_one_native_run_does_not_clear_other_private_evidence():
    from uuid import uuid4

    from app.agent.params.model.environment import ModelEnvironment
    from app.agent.params.subagents.knowledge_researcher.definition import (
        create_knowledge_researcher,
    )

    from tests.fixtures.knowledge_subagent_agent import SyntheticSearchClient

    started = {name: asyncio.Event() for name in ("A", "B", "C")}
    release = asyncio.Event()
    sessions = {}

    class Client(SyntheticSearchClient):
        async def search(self, **kwargs):
            name = kwargs["query"]
            cache.put(
                "same-id",
                (
                    VisualPart(
                        evidence_key=name,
                        mime_type="image/png",
                        data_base64=base64.b64encode(
                            b"\x89PNG\r\n\x1a\n" + name.encode()
                        ).decode(),
                    ),
                ),
                evidence=(safe_image(name),),
            )
            sessions[name] = cache._current.get()
            started[name].set()
            await release.wait()
            assert cache.peek("same-id")[0].evidence_key == name
            return await super().search(**kwargs)

    child = create_knowledge_researcher(
        model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(),
        model=DeterministicChildModel(),
        client=Client(),
    )
    graph = create_deep_agent(
        model=DeterministicParentModel(),
        subagents=[child],
        middleware=[
            KnowledgeVisualScopeMiddleware(knowledge_subagent_name=child["name"])
        ],
    )
    tasks = {
        name: asyncio.create_task(
            graph.ainvoke(
                {"messages": [HumanMessage(content=name)]},
                {"configurable": {"thread_id": str(uuid4())}},
            )
        )
        for name in started
    }
    try:
        await asyncio.wait_for(
            asyncio.gather(*(event.wait() for event in started.values())), 5
        )
        assert len({id(session) for session in sessions.values()}) == 3
        tasks["B"].cancel()
        with pytest.raises(asyncio.CancelledError):
            await tasks["B"]
        assert not sessions["B"].by_tool_call
        assert all(sessions[name].by_tool_call for name in ("A", "C"))
        release.set()
        await asyncio.gather(tasks["A"], tasks["C"])
        assert all(not session.by_tool_call for session in sessions.values())
    finally:
        for task in tasks.values():
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks.values(), return_exceptions=True)


@pytest.mark.asyncio
@pytest.mark.parametrize("resume_search", [False, True])
async def test_standard_same_name_tasks_keep_images_out_of_stream_trace_and_checkpoint(
    monkeypatch, resume_search
):
    from uuid import uuid4

    from app.agent.params.model.environment import ModelEnvironment
    from app.agent.params.subagents.knowledge_researcher.definition import (
        create_knowledge_researcher,
    )
    from app.agent.run_config import normalize_run_config

    from tests.agent.test_subagent_concurrency import ParentModel, wave
    from tests.fixtures.knowledge_subagent_agent import SyntheticSearchClient

    encoded = {
        name: base64.b64encode(b"\x89PNG\r\n\x1a\nPRIVATE_" + name.encode()).decode()
        for name in ("A", "B", "C")
    }
    observed = []
    sessions = []
    spans = []
    calls = {name: 0 for name in encoded}
    from langgraph.types import Command, interrupt

    class Client(SyntheticSearchClient):
        async def search(self, **kwargs):
            name = kwargs["query"]
            calls[name] += 1
            if resume_search and name == "B" and calls[name] == 1:
                interrupt("permit synthetic visual retrieval")
            await asyncio.sleep(0.05)
            response = await super().search(**kwargs)
            evidence = response.evidence[0].model_copy(
                update={
                    "has_visual": True,
                    "mime_type": "image/png",
                    "point_kind": "image",
                }
            )
            return response.model_copy(
                update={
                    "evidence": (evidence,),
                    "visual_parts": (
                        VisualPart(
                            evidence_key=evidence.evidence_key,
                            mime_type="image/png",
                            data_base64=encoded[name],
                        ),
                    ),
                }
            )

    class Model(DeterministicChildModel):
        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            for message in messages:
                if isinstance(message, HumanMessage) and isinstance(
                    message.content, list
                ):
                    name = message.content[0]["text"]
                    images = [
                        block["base64"]
                        for block in message.content
                        if block["type"] == "image"
                    ]
                    assert images == [encoded[name]]
                    observed.append(name)
                    sessions.append(cache._current.get())
            return super()._generate(
                messages, stop=stop, run_manager=run_manager, **kwargs
            )

    class Capture(BaseCallbackHandler):
        def on_chat_model_start(self, serialized, messages, **kwargs):
            spans.append(str(messages))

        def on_chain_end(self, outputs, **kwargs):
            spans.append(str(outputs))

    delegate = create_knowledge_researcher(
        model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(),
        model=Model(),
        client=Client(),
    )
    saver = InMemorySaver()
    parent = create_deep_agent(
        model=ParentModel(responses=[wave(["A", "B", "C"]), AIMessage(content="done")]),
        subagents=[delegate],
        middleware=[
            KnowledgeVisualScopeMiddleware(knowledge_subagent_name=delegate["name"])
        ],
        checkpointer=saver,
    ).with_config(normalize_run_config(None))
    config = {"configurable": {"thread_id": str(uuid4())}, "callbacks": [Capture()]}
    observations = [
        event
        async for event in parent.astream(
            {"messages": [HumanMessage(content="go")]},
            config,
            stream_mode=["messages", "updates", "values", "custom"],
            subgraphs=True,
        )
    ]
    if resume_search:
        paused = await parent.aget_state(config)
        assert any(task.interrupts for task in paused.tasks)
        observations += [
            event
            async for event in parent.astream(
                Command(resume=True),
                config,
                stream_mode=["messages", "updates", "values", "custom"],
                subgraphs=True,
            )
        ]
    assert calls == {"A": 1, "B": 2 if resume_search else 1, "C": 1}
    assert sorted(observed) == ["A", "B", "C"]
    assert len({id(session) for session in sessions}) == 3
    assert cache._current.get() is None
    public = str(observations) + str(spans) + str(saver.storage)
    assert all(image not in public for image in encoded.values())
    assert "search_knowledge" in str(observations)


@pytest.mark.asyncio
async def test_scope_returns_original_command_and_skips_unrelated_tools():
    from langgraph.types import Command

    middleware = KnowledgeVisualScopeMiddleware(
        knowledge_subagent_name="knowledge-researcher"
    )
    original = Command(
        update={
            "messages": [ToolMessage(content="normal text", tool_call_id="real-task")]
        }
    )

    async def knowledge(request):
        assert cache._current.get() is not None
        return original

    result = await middleware.awrap_tool_call(
        SimpleNamespace(
            tool_call={
                "name": "task",
                "id": "real-task",
                "args": {"subagent_type": "knowledge-researcher"},
            }
        ),
        knowledge,
    )
    assert result is original
    assert cache._current.get() is None

    async def other(request):
        assert cache._current.get() is None
        return original

    assert (
        await middleware.awrap_tool_call(
            SimpleNamespace(tool_call={"name": "search_knowledge", "args": {}}), other
        )
        is original
    )
