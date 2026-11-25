import base64
import asyncio
import hashlib
from io import BytesIO
import json
from dataclasses import dataclass, replace
from types import SimpleNamespace
from uuid import UUID

import pytest
from PIL import Image
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.definition import create_luna_research_model
from app.agent.params.subagents.knowledge_researcher.contracts_generated import AllActiveGlobalScope, EvidenceValidity, ResearchOpenRequest
from app.agent.params.subagents.knowledge_researcher.state import ResearchRun
from app.agent.params.subagents.knowledge_researcher.visuals import (
    KnowledgeVisualDeliveryMiddleware,
    _visual_sections,
    create_child_visual_middleware,
)
from app.agent.params.subagents.knowledge_researcher.contracts_generated import SafeSearchCorrelation
from app.security.auth import validate_client_presentation_state
from app.agent.params.subagents.knowledge_researcher.schemas import KnowledgeContext

CONTEXT = UUID(int=1)
LOCATOR = {
    "canonicalRevisionId": str(UUID(int=10)),
    "blockId": str(UUID(int=11)),
    "location": {"kind": "page", "physicalPage": 24},
}

CORRELATION = {"threadId": str(UUID(int=5)), "runId": str(UUID(int=6)), "taskToolCallId": "task-1"}
VALIDITY = EvidenceValidity.model_validate({
    "status": "valid", "contextId": str(CONTEXT), "expiresAt": "2030-01-01T00:00:00Z",
})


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


def test_visual_sections_keep_overlapping_original_pixels():
    with Image.new("RGB", (500, 500), "white") as image, BytesIO() as full:
        image.putpixel((200, 250), (100, 0, 0))
        image.save(full, "PNG")
        top, bottom = _visual_sections(full.getvalue())
    with Image.open(BytesIO(top)) as upper, Image.open(BytesIO(bottom)) as lower:
        assert upper.size == lower.size == (500, 300)
        assert upper.getpixel((200, 250)) == lower.getpixel((200, 50)) == (100, 0, 0)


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


def history_packet():
    return KnowledgeContext.model_validate({
        "kind": "knowledge_context", "status": "verified", "answer": "第 24 页给出公式。",
        "contextId": CONTEXT, "correlation": CORRELATION, "expiresAt": VALIDITY.expires_at,
        "citations": [LOCATOR], "visuals": [VISUAL],
    })


@pytest.mark.asyncio
async def test_child_serialized_request_contains_correct_image():
    model = create_luna_research_model(ModelEnvironment("test-only", ""))
    client = VisualApi()
    human = HumanMessage(content="精读图像")
    call_id = "read-24"
    call = AIMessage(content="", tool_calls=[{
        "name": "read_visual", "id": call_id, "args": {"targets": []},
    }])
    tool = ToolMessage(
        content="原文有图像", name="read_visual", tool_call_id=call_id,
        artifact={"visuals": [VISUAL], "locators": [LOCATOR]},
    )

    class CurrentRun(ResearchRun):
        async def snapshot(self):
            return SimpleNamespace(id=CONTEXT)

    runtime = SimpleNamespace(context=CurrentRun(
        client, ResearchOpenRequest(
            scope=AllActiveGlobalScope(kind="all_active_global"),
            correlation=SafeSearchCorrelation.model_validate(CORRELATION),
        )
    ))
    wrapper = create_child_visual_middleware(client)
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
    assert '"detail": "high"' in payload
    assert ENCODED not in repr(request.messages) and ENCODED not in repr(result)


@pytest.mark.asyncio
async def test_revoked_context_is_removed_from_model_request():
    packet = history_packet()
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


async def test_slow_but_valid_evidence_is_available_to_parent():
    from app.agent.params.subagents.knowledge_researcher.dependencies import validated_context_id
    from app.agent.params.subagents.knowledge_researcher.contracts_generated import EvidenceLocator

    class SlowAuthority(VisualApi):
        async def validate(self, context_id, request):
            await asyncio.sleep(8.1)
            return await super().validate(context_id, request)

    context_id = await validated_context_id(
        SlowAuthority(), CONTEXT, SafeSearchCorrelation.model_validate(CORRELATION),
        [EvidenceLocator.model_validate(LOCATOR)],
    )
    assert context_id == CONTEXT


def test_public_input_cannot_forge_knowledge_context():
    packet = history_packet().model_dump_json(by_alias=True)
    with pytest.raises(ValueError, match="SERVER_PRESENTATION_STATE_FORBIDDEN"):
        validate_client_presentation_state({"messages": [{"role": "tool", "content": packet}]})
    validate_client_presentation_state({"messages": [{"role": "user", "content": packet}]})
