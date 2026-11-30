import asyncio
from types import SimpleNamespace
from uuid import UUID

import pytest
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from deepagents.middleware.summarization import SummarizationMiddleware
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from src.agent.models.environment import ModelEnvironment
from src.agent.subagents.knowledge_researcher.client import KnowledgeSearchClientError
from src.agent.subagents.knowledge_researcher.definition import create_luna_research_model
from src.agent.subagents.knowledge_researcher.dependencies import (
    KNOWLEDGE_DEPENDENCIES,
    KnowledgeSafeSummarization,
    project_valid_knowledge,
    validate_knowledge_dependencies,
)
from src.agent.subagents.knowledge_researcher.schemas import KNOWLEDGE_SOURCE_REVIEW
from src.agent.subagents.knowledge_researcher.visuals import KnowledgeVisualDeliveryMiddleware
from src.interfaces.langgraph.auth import validate_client_presentation_state
from tests.agent.test_knowledge_context_delivery import Request, VALIDITY, VisualApi, history_packet
from tests.integration.agent.test_knowledge_task_roundtrip import Scripted as ResearchModel


THREAD = UUID(int=5)
SENSITIVE = "已读取被停用公式"


def _conversation():
    packet = history_packet()
    return [
        AIMessage(id="research", content="", tool_calls=[{
            "name": "task", "id": "task-1", "args": {"subagent_type": "knowledge-researcher"},
        }]),
        ToolMessage(id="evidence", name="task", tool_call_id="task-1", content=packet.model_dump_json()),
    ]


@pytest.mark.asyncio
async def test_deleted_evidence_and_derived_summary_excluded():
    messages = [*_conversation(), HumanMessage(
        id="summary", content=SENSITIVE, response_metadata={KNOWLEDGE_DEPENDENCIES: ["task-1"]},
    )]
    validation = await validate_knowledge_dependencies(messages, VisualApi(valid=False), THREAD)
    projected = project_valid_knowledge(messages, validation)
    assert SENSITIVE not in repr(projected) and "第 24 页" not in repr(projected)
    assert SENSITIVE in repr(messages)


@pytest.mark.asyncio
async def test_projection_keeps_tool_call_pairs():
    messages = [*_conversation(), AIMessage(
        id="derived", content=SENSITIVE,
        tool_calls=[{"name": "example", "id": "followup", "args": {"value": SENSITIVE}}],
        response_metadata={KNOWLEDGE_DEPENDENCIES: ["task-1"]},
    ), ToolMessage(id="followup-result", content=SENSITIVE, tool_call_id="followup")]
    validation = await validate_knowledge_dependencies(messages, VisualApi(valid=False), THREAD)
    projected = project_valid_knowledge(messages, validation)
    assert SENSITIVE not in repr(projected)
    assert projected[2].tool_calls[0]["id"] == projected[3].tool_call_id == "followup"
    assert projected[2].tool_calls[0]["args"] == {}


@pytest.mark.asyncio
async def test_revocation_before_publish_blocks_valid_answer():
    class RevokedApi(VisualApi):
        async def validate(self, context_id, request):
            if not self.valid:
                raise KnowledgeSearchClientError("research_context_stale")
            return await super().validate(context_id, request)

    client = RevokedApi()
    middleware = KnowledgeVisualDeliveryMiddleware(SimpleNamespace(thread_id=THREAD), client)
    model = create_luna_research_model(ModelEnvironment("test-only", ""))

    async def handler(projected):
        assert "第 24 页" in projected.messages[-1].text
        client.valid = False
        return AIMessage(content=SENSITIVE)

    response = await middleware.awrap_model_call(Request(_conversation(), model, None), handler)
    assert SENSITIVE not in response.content and "重新研究" in response.content
    assert response.response_metadata[KNOWLEDGE_SOURCE_REVIEW] == [
        {"taskToolCallId": "task-1", "status": "revoked"},
    ]


@pytest.mark.asyncio
async def test_resume_rechecks_expired_context():
    class RenewingApi(VisualApi):
        async def validate(self, context_id, request):
            self.requests.append(context_id)
            return VALIDITY.model_copy(update={"context_id": UUID(int=103)})

    messages = _conversation()
    expired = history_packet().model_copy(update={
        "expires_at": VALIDITY.expires_at.replace(year=2000),
    })
    messages[1].content = expired.model_dump_json()
    client = RenewingApi()
    validation = await validate_knowledge_dependencies(messages, client, THREAD)
    assert validation.context_ids["task-1"] == UUID(int=103)
    assert client.requests == [expired.context_id]


@pytest.mark.asyncio
async def test_parallel_tool_calls_share_only_the_inflight_evidence_check():
    started = asyncio.Event()
    release = asyncio.Event()

    class BlockingApi(VisualApi):
        async def validate(self, context_id, request):
            self.requests.append(request)
            started.set()
            await release.wait()
            if not self.valid:
                raise KnowledgeSearchClientError("research_context_stale")
            return await super().validate(context_id, request)

    client = BlockingApi()
    middleware = KnowledgeVisualDeliveryMiddleware(SimpleNamespace(thread_id=THREAD), client)
    calls = [
        {"name": name, "id": name, "args": {}}
        for name in ("analyze_objects", "capture_viewport")
    ]
    history = [*_conversation(), AIMessage(
        id="batch", content="", tool_calls=calls,
        response_metadata={KNOWLEDGE_DEPENDENCIES: ["task-1"]},
    )]
    requests = [SimpleNamespace(state={"messages": history}, tool_call=call) for call in calls]

    async def execute(request):
        return request.tool_call["name"]

    first = asyncio.create_task(middleware.awrap_tool_call(requests[0], execute))
    await started.wait()
    second = asyncio.create_task(middleware.awrap_tool_call(requests[1], execute))
    await asyncio.sleep(0)
    release.set()
    assert await asyncio.gather(first, second) == ["analyze_objects", "capture_viewport"]
    assert len(client.requests) == 1

    client.valid = False
    result = await middleware.awrap_tool_call(requests[1], execute)
    assert isinstance(result, ToolMessage)
    assert result.name == "capture_viewport" and result.status == "error"
    assert "已失效" in result.content


@pytest.mark.asyncio
async def test_temporary_evidence_check_failure_blocks_the_named_tool():
    class UnavailableApi(VisualApi):
        async def validate(self, context_id, request):
            raise TimeoutError

    call = {"name": "capture_viewport", "id": "capture", "args": {}}
    messages = [*_conversation(), AIMessage(
        id="batch", content="", tool_calls=[call],
        response_metadata={KNOWLEDGE_DEPENDENCIES: ["task-1"]},
    )]
    middleware = KnowledgeVisualDeliveryMiddleware(SimpleNamespace(thread_id=THREAD), UnavailableApi())

    async def execute(request):
        pytest.fail("Tool dispatched without evidence authorization")

    result = await middleware.awrap_tool_call(SimpleNamespace(state={"messages": messages}, tool_call=call), execute)
    assert isinstance(result, ToolMessage)
    assert result.name == "capture_viewport" and result.status == "error"
    assert "暂时无法复核" in result.content and "已失效" not in result.content


@pytest.mark.asyncio
async def test_native_stream_holds_revoked_answer_until_revalidated():
    client = VisualApi()

    class RevokingModel(ResearchModel):
        def _generate(self, messages, *args, **kwargs):
            assert "第 24 页" in repr(messages)
            client.valid = False
            return super()._generate(messages, *args, **kwargs)

    saver = InMemorySaver()
    graph = create_deep_agent(
        model=RevokingModel(responses=[AIMessage(content=SENSITIVE)]),
        checkpointer=saver,
        middleware=[KnowledgeVisualDeliveryMiddleware(SimpleNamespace(thread_id=THREAD), client)],
    )
    config = {"configurable": {"thread_id": str(THREAD)}}
    events = [event async for event in graph.astream(
        {"messages": [HumanMessage(content="复核公式"), *_conversation()]}, config,
        stream_mode=["messages", "values", "updates", "checkpoints", "tasks"],
    )]
    assert SENSITIVE not in repr(events) and "重新研究" in repr(events)
    assert SENSITIVE not in repr(list(saver.list(config)))


@pytest.mark.asyncio
async def test_official_compaction_keeps_scoped_content_out_of_summary_and_offload(tmp_path):
    seen = []

    class SummaryModel(ResearchModel):
        def _generate(self, messages, *args, **kwargs):
            seen.extend(messages)
            return super()._generate(messages, *args, **kwargs)

    backend = FilesystemBackend(root_dir=tmp_path, virtual_mode=True)
    summary = SummarizationMiddleware(
        model=SummaryModel(responses=[AIMessage(content="合成摘要")]),
        backend=backend, trigger=("messages", 6), keep=("messages", 2),
    )
    graph = create_deep_agent(
        model=ResearchModel(responses=[AIMessage(content="新答案")]), backend=backend,
        middleware=[
            KnowledgeSafeSummarization(summary),
            KnowledgeVisualDeliveryMiddleware(SimpleNamespace(thread_id=THREAD), VisualApi(valid=False)),
        ],
    )
    derived = AIMessage(
        id="derived", content=SENSITIVE, response_metadata={KNOWLEDGE_DEPENDENCIES: ["task-1"]},
    )
    result = await graph.ainvoke({"messages": [
        HumanMessage(content="请查公式"), *_conversation(), derived,
        HumanMessage(content="换话题"), AIMessage(content="好"), HumanMessage(content="新问题"),
    ]})
    assert seen and SENSITIVE not in repr(seen) and "第 24 页" not in repr(seen)
    archive = list(tmp_path.rglob("*.md"))
    assert archive
    assert all(SENSITIVE not in path.read_text(encoding="utf-8") for path in archive)
    assert any(message.content == SENSITIVE for message in result["messages"])


def test_clients_cannot_seed_dependency_metadata():
    with pytest.raises(ValueError, match="SERVER_PRESENTATION_STATE_FORBIDDEN"):
        validate_client_presentation_state({"messages": [
            AIMessage(content=SENSITIVE, response_metadata={KNOWLEDGE_DEPENDENCIES: ["task-1"]}),
        ]})
