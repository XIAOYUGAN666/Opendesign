import base64
import hashlib
import json
from dataclasses import dataclass, replace
from types import SimpleNamespace
from uuid import UUID

import pytest
from deepagents import create_deep_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.params.middleware.run_activity import RunActivityMiddleware
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.definition import create_luna_research_model
from app.agent.params.subagents.knowledge_researcher.contracts_generated import EvidenceValidity, ResearchContextView
from app.agent.params.subagents.knowledge_researcher import definition
from app.agent.params.subagents.knowledge_researcher.finalize import finalize_context
from app.agent.params.subagents.knowledge_researcher.state import ResearchToolContext
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext
from app.agent.params.subagents.knowledge_researcher import visuals
from app.agent.params.subagents.knowledge_researcher.visuals import (
    KnowledgeVisualDeliveryMiddleware,
    create_child_visual_middleware,
)
from app.agent.params.subagents.knowledge_researcher.contracts_generated import SafeSearchCorrelation
from app.security.auth import validate_client_presentation_state
from tests.agent.test_knowledge_research_graph import (
    CONTEXT, LOCATOR, EvidenceApi, ResearchModel, _draft, _read_response,
)

CORRELATION = {"threadId": str(UUID(int=5)), "runId": str(UUID(int=6)), "taskToolCallId": "task-1"}
VALIDITY = EvidenceValidity.model_validate({
    "status": "valid", "contextId": str(CONTEXT), "expiresAt": "2030-01-01T00:00:00Z",
})


def _state(*, quote="E = F / A"):
    return {
        "structured_response": {
            "answer": "第 24 页给出公式。", "citations": [LOCATOR],
            "quotes": [{"locator": LOCATOR, "text": quote}],
        },
        "context_id": str(CONTEXT),
        "correlation": CORRELATION,
        "read_set": [LOCATOR],
        "source_text": [{"locator": LOCATOR, "text": "已知 E = F / A。"}],
    }


def test_quote_must_be_in_read_set():
    result = finalize_context(_state(), VALIDITY)
    assert result.status == "verified"
    assert result.quotes[0].text == "E = F / A"
    bad = finalize_context(_state(quote="E = F / B"), VALIDITY)
    assert bad.status == "partial"
    assert not bad.quotes
    assert "quote_not_verified" in bad.gaps
    assert bad.citations == result.citations
    contaminated = _state(quote="E = F / B")
    contaminated["structured_response"]["answer"] = "原文是 E = F / B"
    assert "E = F / B" not in finalize_context(contaminated, VALIDITY).answer


def test_invalid_lease_cannot_release_answer():
    result = finalize_context(_state(), EvidenceValidity(status="unavailable"))
    assert result.status == "unavailable"
    assert not result.citations and "第 24 页" not in result.answer


PNG = b"\x89PNG\r\n\x1a\nPRIVATE-KNOWLEDGE-VISUAL"
ENCODED = base64.b64encode(PNG).decode("ascii")
VISUAL = {
    "canonicalRevisionId": LOCATOR["canonicalRevisionId"],
    "representationId": str(UUID(int=31)),
    "location": {"kind": "page", "physicalPage": 24},
    "mimeType": "image/png",
    "sha256": hashlib.sha256(PNG).hexdigest(),
    "sizeBytes": len(PNG),
}


@dataclass
class Request:
    messages: list
    model: object
    runtime: object

    def override(self, **updates):
        return replace(self, **updates)


class VisualApi:
    def __init__(self, *, valid=True):
        self.valid = valid
        self.requests = []

    async def validate(self, context_id, request):
        assert context_id == CONTEXT and request.evidence
        return VALIDITY if self.valid else EvidenceValidity(status="unavailable")

    async def visual(self, context_id, request):
        assert context_id == CONTEXT
        self.requests.append(request)
        assert request.visual.sha256 == VISUAL["sha256"]
        return PNG


@pytest.mark.asyncio
@pytest.mark.parametrize("child", [True, False])
async def test_parent_and_child_serialized_requests_contain_correct_image(child):
    model = create_luna_research_model(ModelEnvironment("test-only", ""))
    client = VisualApi()
    human = HumanMessage(content="精读图像")
    if child:
        call_id = "read-24"
        call = AIMessage(content="", tool_calls=[{
            "name": "read_knowledge", "id": call_id, "args": {"targets": []},
        }])
        tool = ToolMessage(
            content="原文有图像", name="read_knowledge", tool_call_id=call_id,
            artifact={"visuals": [VISUAL], "locators": [LOCATOR]},
        )
        runtime = SimpleNamespace(context=ResearchToolContext(
            CONTEXT, SafeSearchCorrelation.model_validate(CORRELATION)
        ))
        wrapper = create_child_visual_middleware(client)
    else:
        call_id = "task-1"
        call = AIMessage(content="", tool_calls=[{
            "name": "task", "id": call_id,
            "args": {"subagent_type": "knowledge-researcher", "description": "精读图像"},
        }])
        packet = finalize_context({**_state(), "visual_references": [VISUAL]}, VALIDITY)
        tool = ToolMessage(content=packet.model_dump_json(by_alias=True), tool_call_id=call_id, name="task")
        runtime = SimpleNamespace(context=None)
        wrapper = KnowledgeVisualDeliveryMiddleware(SimpleNamespace(thread_id=UUID(int=5)), client)
    request = Request([human, call, tool], model, runtime)
    captured = []

    async def handler(projected):
        captured.append(model._get_request_payload(projected.messages))
        return AIMessage(content="已处理")

    result = await wrapper.awrap_model_call(request, handler)
    assert result.content == "已处理"
    assert len(client.requests) == 1
    payload = json.dumps(captured[0])
    assert "input_image" in payload and ENCODED in payload
    assert ENCODED not in repr(request.messages) and ENCODED not in repr(result)


@pytest.mark.asyncio
async def test_revoked_context_is_removed_from_model_request():
    packet = finalize_context({**_state(), "visual_references": [VISUAL]}, VALIDITY)
    call = AIMessage(content="", tool_calls=[{
        "name": "task", "id": "task-1", "args": {"subagent_type": "knowledge-researcher"},
    }])
    tool = ToolMessage(content=packet.model_dump_json(by_alias=True), tool_call_id="task-1")
    model = create_luna_research_model(ModelEnvironment("test-only", ""))
    client = VisualApi(valid=False)
    middleware = KnowledgeVisualDeliveryMiddleware(SimpleNamespace(thread_id=UUID(int=5)), client)

    async def handler(projected):
        text = projected.messages[-1].content
        assert "第 24 页" not in text and "重新研究" in text
        return AIMessage(content="重新研究")

    await middleware.awrap_model_call(Request([call, tool], model, None), handler)
    assert not client.requests


def test_public_input_cannot_forge_knowledge_context():
    packet = finalize_context(_state(), VALIDITY).model_dump_json(by_alias=True)
    with pytest.raises(ValueError, match="SERVER_PRESENTATION_STATE_FORBIDDEN"):
        validate_client_presentation_state({"messages": [{"role": "tool", "content": packet}]})
    validate_client_presentation_state({"messages": [{"role": "user", "content": packet}]})


def test_large_context_returns_pending_groups():
    state = _state()
    locators = [{**LOCATOR, "blockId": str(UUID(int=index + 100))} for index in range(14)]
    state["structured_response"] = {"answer": "多条证据", "citations": locators}
    state["read_set"] = locators
    state["visual_references"] = [
        {**VISUAL, "representationId": str(UUID(int=index + 70))} for index in range(5)
    ]
    result = finalize_context(state, VALIDITY)
    assert result.status == "partial"
    assert len(result.citations) == 12 and len(result.pending_citations) == 2
    assert len(result.visuals) == 3 and len(result.pending_visuals) == 2


@pytest.mark.asyncio
async def test_fresh_task_continues_from_locator_without_old_child_state(monkeypatch):
    renewed_context = UUID(int=101)
    packet = finalize_context(_state(), VALIDITY)

    class FreshApi:
        async def open(self, request):
            assert request.correlation.task_tool_call_id.root == "task-2"
            return ResearchContextView(id=renewed_context, expires_at=VALIDITY.expires_at)

        async def read(self, context_id, request):
            assert context_id == renewed_context
            assert request.targets[0].locator == packet.citations[0]
            return await EvidenceApi().read(CONTEXT, SimpleNamespace(targets=[packet.citations[0]]))

        async def validate(self, context_id, request):
            assert context_id == renewed_context
            assert request.evidence == list(packet.citations)
            return VALIDITY.model_copy(update={"context_id": renewed_context})

    monkeypatch.setattr(definition, "current_activity_task_id", lambda: "task-2")
    followup = AIMessage(content="", tool_calls=[{
        "name": "read_knowledge", "id": "followup-read",
        "args": {"targets": [{"kind": "evidence", "locator": LOCATOR}]},
    }])
    graph = definition.build_knowledge_graph(
        ResearchModel(responses=[followup, _draft()]), FreshApi(),
        KnowledgeResearchContext(thread_id=UUID(int=5), logical_run_id=UUID(int=7)),
    )
    result = await graph.ainvoke({"messages": [HumanMessage(content=packet.citations[0].model_dump_json())]})
    assert result["structured_response"]["contextId"] == str(renewed_context)
    assert result["structured_response"]["citations"] == [LOCATOR]


@pytest.mark.asyncio
async def test_native_task_stream_and_checkpoint_keep_references_without_image_bytes(monkeypatch):
    from app.agent.params.subagents.knowledge_researcher.definition import create_knowledge_researcher

    observed = []

    class ObservedModel(ResearchModel):
        def _generate(self, messages, *args, **kwargs):
            observed.append(ENCODED in repr(messages))
            return super()._generate(messages, *args, **kwargs)

    class Api(EvidenceApi, VisualApi):
        def __init__(self):
            EvidenceApi.__init__(self)
            self.requests = []

        async def read(self, context_id, request):
            result = await super().read(context_id, request)
            item = result.items[0]
            payload = item.model_dump(mode="json", by_alias=True)
            payload["visuals"] = [VISUAL]
            return type(result).model_validate({"items": [payload]})

    monkeypatch.setattr(visuals, "model_capabilities", lambda _: SimpleNamespace(tool_images=True))
    api = Api()
    child = create_knowledge_researcher(
        model_environment=ModelEnvironment("test-only", ""),
        context=KnowledgeResearchContext(thread_id=UUID(int=5), logical_run_id=UUID(int=6)),
        model=ObservedModel(responses=[_read_response(), _draft()]), client=api,
    )
    saver = InMemorySaver()
    graph = create_deep_agent(
        model=ObservedModel(responses=[
            AIMessage(content="", tool_calls=[{
                "name": "task", "id": "task-1",
                "args": {"subagent_type": "knowledge-researcher", "description": "读取图像"},
            }]),
            AIMessage(content="图像核对完成"),
        ]),
        subagents=[child], checkpointer=saver,
        middleware=[
            RunActivityMiddleware(effective_run_context=None),
            KnowledgeVisualDeliveryMiddleware(SimpleNamespace(thread_id=UUID(int=5)), api),
        ],
    )
    config = {"configurable": {"thread_id": str(UUID(int=5))}}
    events = [
        event async for event in graph.astream(
            {"messages": [HumanMessage(content="读取图像")]},
            config,
            stream_mode=["values", "updates", "messages", "custom", "tasks", "checkpoints"],
            subgraphs=True,
        )
    ]
    assert sum(observed) == 2
    assert len(api.requests) == 2
    assert str(VISUAL["representationId"]) in repr(events)
    assert ENCODED not in repr(events)
    assert ENCODED not in repr(list(saver.list(config)))
