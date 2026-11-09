import json
from uuid import UUID
from types import SimpleNamespace

import pytest
from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agent.params.subagents.knowledge_researcher import definition
from app.agent.params.middleware.run_activity import RunActivityMiddleware
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    BrowseResult,
    EvidenceValidity,
    ReadResult,
    ResearchContextView,
    SearchResult,
)
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext
from app.agent.params.subagents.knowledge_researcher.tools import _read_model_view
from app.agent.run_context import EffectiveRunContext

CONTEXT = UUID(int=1)
DOCUMENT = UUID(int=2)
LOCATOR = {
    "canonicalRevisionId": str(UUID(int=3)),
    "blockId": str(UUID(int=4)),
    "location": {"kind": "page", "physicalPage": 24},
}


def test_long_multi_target_read_retains_later_page_and_resumable_offsets():
    result = ReadResult.model_validate({"items": [
        {"status": "ok", "blocks": [{
            "locator": {**LOCATOR, "location": {"kind": "page", "physicalPage": page}},
            "kind": "table", "text": "测试表格内容" * 1500,
            "textFormat": "html", "textOffset": 100,
        }]}
        for page in (9, 10)
    ]})
    text = _read_model_view(result)
    items = json.loads(text.split("\n", 1)[1])["items"]
    blocks = [item["blocks"][0] for item in items]
    assert len(text) < 10_200
    assert [block["locator"]["location"]["physicalPage"] for block in blocks] == [9, 10]
    assert all(block["nextTextOffset"] == 100 + len(block["text"]) for block in blocks)


class ResearchModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


class EvidenceApi:
    def __init__(self):
        self.calls = []

    async def open(self, request):
        self.calls.append("open")
        assert request.correlation.model_dump(mode="json")["task_tool_call_id"] == "task-1"
        return ResearchContextView.model_validate({
            "id": str(CONTEXT), "expiresAt": "2030-01-01T00:00:00Z",
        })

    async def read(self, context_id, request):
        assert context_id == CONTEXT
        self.calls.append("read")
        assert request.targets[0].location.physical_page == 24
        return ReadResult.model_validate({
            "items": [{"status": "ok", "blocks": [{
                "locator": LOCATOR, "kind": "formula", "text": "E = F / A",
                "textFormat": "latex", "textOffset": 0, "captions": ["合成式 (1)"],
                "footnotes": ["保持单位一致"],
            }]}],
        })

    async def validate(self, context_id, request):
        assert context_id == CONTEXT and request.evidence
        self.calls.append("validate")
        return EvidenceValidity.model_validate({
            "status": "valid", "contextId": str(CONTEXT), "expiresAt": "2030-01-01T00:00:00Z",
        })


def _read_response():
    return AIMessage(content="", tool_calls=[{
        "name": "read_knowledge", "id": "read-24",
        "args": {"targets": [{"kind": "location", "document_id": str(DOCUMENT),
                             "location": {"kind": "page", "physical_page": 24}}]},
    }])


def _draft(locator=LOCATOR, gaps=()):
    return AIMessage(content="", tool_calls=[{
        "name": "KnowledgeDraft", "id": "draft",
        "args": {"answer": "公式是 E = F / A。", "citations": [locator], "gaps": list(gaps)},
    }])


@pytest.mark.asyncio
async def test_model_timeout_retains_completed_exact_read_for_validation(monkeypatch):
    monkeypatch.setattr(definition, "current_activity_task_id", lambda: "task-1")

    class TimedOutAfterRead(ResearchModel):
        async def _agenerate(self, *args, **kwargs):
            if self.i == 1:
                raise TimeoutError
            return await super()._agenerate(*args, **kwargs)

    api = EvidenceApi()
    graph = definition.build_knowledge_graph(
        TimedOutAfterRead(responses=[_read_response(), _draft()]), api,
        KnowledgeResearchContext(thread_id=UUID(int=5), logical_run_id=UUID(int=6)),
    )
    result = await graph.ainvoke({"messages": [HumanMessage(content="读取第24页公式")]})
    packet = result["structured_response"]
    assert packet["status"] == "partial" and "research_timeout" in packet["gaps"]
    assert packet["citations"][0]["blockId"] == LOCATOR["blockId"]
    assert packet["quotes"][0]["text"] == "E = F / A"
    assert api.calls[:2] == ["open", "read"]
    assert api.calls[2:] and set(api.calls[2:]) == {"validate"}


@pytest.mark.asyncio
async def test_verified_catalog_is_delivered_without_inventing_a_block_citation(monkeypatch):
    monkeypatch.setattr(definition, "current_activity_task_id", lambda: "task-1")

    class CatalogApi(EvidenceApi):
        async def browse(self, context_id, request):
            assert context_id == CONTEXT and request.kind == "documents"
            return BrowseResult.model_validate({
                "status": "ok", "coverage": "verified", "exhausted": True,
                "entries": [{"kind": "document", "id": str(DOCUMENT), "baseId": str(UUID(int=8)), "name": "合成目录文件"}],
            })

        async def validate(self, context_id, request):
            assert not request.evidence
            return EvidenceValidity.model_validate({
                "status": "valid", "contextId": str(CONTEXT), "expiresAt": "2030-01-01T00:00:00Z",
            })

    graph = definition.build_knowledge_graph(
        ResearchModel(responses=[
            AIMessage(content="", tool_calls=[{
                "name": "browse_knowledge", "id": "catalog", "args": {"kind": "documents"},
            }]),
            AIMessage(content="", tool_calls=[{
                "name": "KnowledgeDraft", "id": "draft", "args": {"answer": "目录", "catalog_only": True},
            }]),
        ]), CatalogApi(), KnowledgeResearchContext(thread_id=UUID(int=5), logical_run_id=UUID(int=6)),
    )
    result = await graph.ainvoke({"messages": [HumanMessage(content="有哪些资料")]})
    packet = result["structured_response"]
    assert packet["status"] == "verified" and packet["citations"] == []
    assert packet["catalog"][0]["result"]["entries"][0]["name"] == "合成目录文件"


@pytest.mark.asyncio
async def test_exact_task_reads_without_search_and_hides_private_state(monkeypatch):
    monkeypatch.setattr(definition, "current_activity_task_id", lambda: "task-1")
    client = EvidenceApi()
    graph = definition.build_knowledge_graph(
        ResearchModel(responses=[_read_response(), _draft()]),
        client,
        KnowledgeResearchContext(thread_id=UUID(int=5), logical_run_id=UUID(int=6)),
    )
    result = await graph.ainvoke({"messages": [HumanMessage(content="精读第 24 页公式")]})
    assert client.calls == ["open", "read", "validate", "validate", "validate"]
    assert set(result) == {"messages", "structured_response", "ui"}
    assert result["ui"] == []
    assert result["structured_response"]["citations"] == [LOCATOR]


@pytest.mark.asyncio
async def test_citation_from_other_task_is_rejected(monkeypatch):
    monkeypatch.setattr(definition, "current_activity_task_id", lambda: "task-1")
    forged = {**LOCATOR, "blockId": str(UUID(int=500))}
    client = EvidenceApi()
    graph = definition.build_knowledge_graph(
        ResearchModel(responses=[_read_response(), _draft(forged), _draft(forged)]),
        client,
        KnowledgeResearchContext(thread_id=UUID(int=5), logical_run_id=UUID(int=6)),
    )
    result = await graph.ainvoke({"messages": [HumanMessage(content="精读第 24 页公式")]})
    assert client.calls == ["open", "read", "validate", "validate", "validate", "validate"]
    assert result["structured_response"]["citations"] == []
    assert result["structured_response"]["gaps"] == ["citation_not_verified"]


@pytest.mark.asyncio
async def test_native_task_delivers_structured_output_without_private_state():
    api = EvidenceApi()
    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment("test", ""),
        context=KnowledgeResearchContext(thread_id=UUID(int=5), logical_run_id=UUID(int=6)),
        model=ResearchModel(responses=[_read_response(), _draft()]),
        client=api,
    )
    parent = create_deep_agent(
        model=ResearchModel(responses=[
            AIMessage(content="", tool_calls=[{
                "id": "task-1", "name": "task",
                "args": {"subagent_type": "knowledge-researcher", "description": "精读第 24 页"},
            }]),
            AIMessage(content="已核对"),
        ]),
        subagents=[child],
        middleware=[RunActivityMiddleware(effective_run_context=None)],
    )
    result = await parent.ainvoke({"messages": [HumanMessage(content="精读第 24 页")]})
    task = next(message for message in result["messages"] if isinstance(message, ToolMessage))
    assert "E = F / A" in task.content
    assert "read_set" not in result and "context_id" not in result
    assert api.calls == ["open", "read", "validate", "validate", "validate"]


@pytest.mark.asyncio
async def test_parent_image_ref_reaches_only_scoped_knowledge_tool(monkeypatch):
    attachment = UUID(int=71)
    effective = EffectiveRunContext(
        thread_id=UUID(int=5), logical_run_id=UUID(int=6), workspace_id=UUID(int=7),
        workspace_binding_version=2, web_access_enabled=False, permission_profile="ask_user",
        permission_profile_revision=1, reviewer_route="human",
    )

    class Attachments:
        def __init__(self, environment):
            pass

        async def metadata(self, scope, identifier):
            assert identifier == attachment and scope.thread_id == effective.thread_id
            return SimpleNamespace(status="referenced", mime_type="image/png")

    class ImageApi(EvidenceApi):
        async def search_context(self, context_id, request):
            assert context_id == CONTEXT and request.image.attachment_id == attachment
            assert request.image.scope.thread_id == effective.thread_id
            self.calls.append("image-search")
            return SearchResult.model_validate({"status": "ok", "hits": [{
                "locator": LOCATOR, "knowledgeBaseId": str(UUID(int=8)), "documentId": str(DOCUMENT),
                "documentName": "合成", "kind": "image", "excerpt": "图像证据",
                "branches": ["visual_dense"], "queryIndices": [0],
            }]})

    monkeypatch.setattr(definition, "AttachmentClient", Attachments)
    monkeypatch.setattr(definition, "load_api_server_environment", lambda _: object())
    api = ImageApi()
    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment("test", ""),
        context=KnowledgeResearchContext(),
        effective_run_context=effective,
        model=ResearchModel(responses=[
            AIMessage(content="", tool_calls=[{
                "id": "image-search", "name": "search_knowledge", "args": {"queries": [{}]},
            }]),
            _draft(),
        ]),
        client=api,
    )
    parent = create_deep_agent(
        model=ResearchModel(responses=[
            AIMessage(content="", tool_calls=[{
                "id": "task-1", "name": "task",
                "args": {"subagent_type": "knowledge-researcher", "description": "找相似图"},
            }]),
            AIMessage(content="已核对"),
        ]),
        subagents=[child],
        middleware=[RunActivityMiddleware(effective_run_context=None)],
    )
    result = await parent.ainvoke({"messages": [HumanMessage(content=[
        {"type": "text", "text": "找相似图"},
        {"type": "file", "source_type": "id", "id": str(attachment)},
    ])]})
    task = next(message for message in result["messages"] if isinstance(message, ToolMessage))
    assert str(attachment) not in task.content
    assert api.calls == ["open", "image-search", "validate", "validate", "validate"]
