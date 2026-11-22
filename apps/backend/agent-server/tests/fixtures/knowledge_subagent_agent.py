"""Deterministic Deep Agents stream fixture; no Qdrant, provider, or billable model calls."""

from __future__ import annotations

import asyncio
import hashlib
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.definition import (
    create_knowledge_researcher,
)
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    ChunkAddress,
    ChunkReadItem,
    ChunkReadResult,
    DenseEncoding,
    EvidenceValidity,
    KnowledgeIndexProfile,
    OriginalChunkView,
    PageLocation,
    PublicationSnapshotView,
    PublishedLibraryIndexView,
    PublishedRevisionView,
    ResearchContextView,
    EvidenceLocator,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.models import LocatedChunk, RetrievalResult
from app.agent.params.middleware.run_activity import RunActivityMiddleware
from app.agent.run_config import normalize_run_config
from deepagents import create_deep_agent
from deepagents.middleware.subagents import CompiledSubAgent, SubAgent
from langchain.tools import tool
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    ToolMessage,
)
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

SOURCE = UUID(int=5, version=4)
TEXT = "合成跨度为 12 米。"
LOCATOR = EvidenceLocator(
    canonical_revision_id=UUID(int=3, version=4), block_id=UUID(int=4, version=4),
    location=PageLocation(kind="page", physical_page=1),
)
BASE_ID = UUID(int=1, version=4)
DOCUMENT_ID = UUID(int=2, version=4)
DOCUMENT_NAME = "合成文档.pdf"


class SyntheticAuthority:
    async def open(self, request):
        digest = hashlib.sha256(request.correlation.model_dump_json().encode()).digest()
        return ResearchContextView.model_validate({
            "id": str(UUID(bytes=digest[:16])), "expiresAt": "2030-01-01T00:00:00Z",
        })

    async def validate(self, context_id, request):
        assert request.evidence
        return EvidenceValidity.model_validate({
            "status": "valid", "contextId": str(context_id), "expiresAt": "2030-01-01T00:00:00Z",
        })

    async def search_fixture(self, query: str) -> RetrievalResult:
        if "取消" in query:
            await asyncio.sleep(3)
        elif "执行过程" in query:
            async with httpx.AsyncClient(timeout=25) as http:
                response = await http.get(
                    "http://127.0.0.1:8124/__fixture__/knowledge-response",
                    headers={"Authorization": "Bearer " + "e" * 64},
                )
                response.raise_for_status()
        if "失败" in query:
            raise KnowledgeSearchClientError("qdrant_unavailable")
        count = 0 if "无证据" in query else 12 if "多证据" in query else 1
        hits = tuple(
            LocatedChunk(
                point_id=UUID(int=4 + offset, version=4), chunk_id=UUID(int=4 + offset, version=4),
                knowledge_base_id=BASE_ID, document_id=DOCUMENT_ID,
                canonical_revision_id=LOCATOR.canonical_revision_id,
                source_revision_id=SOURCE, document_name=DOCUMENT_NAME,
                source_locations=[LOCATOR.location],
                excerpt=TEXT if count == 1 else TEXT + "工程证据ABC-123。" * 18,
            )
            for offset in range(count)
        )
        return RetrievalResult(query=query, hits=hits)

    async def open_publication_snapshot(self, request):
        current = await self.open(request)
        library = PublishedLibraryIndexView(
            knowledge_base_id=BASE_ID,
            collection="fixture-index", encoding_id="fixture", dense_space_id="fixture",
            profile=KnowledgeIndexProfile(encoding=DenseEncoding(dimensions=2, model="fixture")),
        )
        member = PublishedRevisionView(
            knowledge_base_id=library.knowledge_base_id, document_id=DOCUMENT_ID,
            canonical_revision_id=LOCATOR.canonical_revision_id,
            source_revision_id=SOURCE, metadata_revision=1,
        )
        return PublicationSnapshotView(
            id=current.id, expires_at=datetime.now(UTC) + timedelta(hours=1), catalog_revision=1,
            knowledge_base_ids=[library.knowledge_base_id], members=[member], libraries=[library],
            artifacts=[], index=None,
        )

    async def read_chunks(self, context_id, request):
        items = []
        for target in request.targets:
            address = ChunkAddress(
                canonical_revision_id=target.canonical_revision_id,
                source_revision_id=target.source_revision_id, chunk_id=target.chunk_id,
            )
            end = target.end.root if target.end is not None else len(TEXT)
            location = PageLocation(kind="page", physical_page=1)
            original = OriginalChunkView(
                **address.model_dump(), knowledge_base_id=BASE_ID,
                document_id=DOCUMENT_ID, document_name=DOCUMENT_NAME,
                original=True, text_format="plain", text=TEXT[target.start:end], start=target.start,
                end=end, locators=[LOCATOR.model_copy(update={"block_id": address.chunk_id})],
                source_locations=[location],
            )
            items.append(ChunkReadItem(address=address, primary=original))
        return ChunkReadResult(items=items)

    @asynccontextmanager
    async def engine(self):
        async def search(snapshot, request, mode):
            return [await self.search_fixture(query) for query in request.queries]

        yield SimpleNamespace(search=search)


def _last_human(messages: list[BaseMessage]) -> str:
    return next(
        (
            str(message.content)
            for message in reversed(messages)
            if isinstance(message, HumanMessage)
        ),
        "",
    )


class DeterministicModel(BaseChatModel):
    """Synthetic model I/O that exercises the native provider streaming contract."""

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        result = self._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
        message = result.generations[0].message
        yield ChatGenerationChunk(
            message=AIMessageChunk(**message.model_dump(exclude={"type"})),
        )


class DeterministicChildModel(DeterministicModel):
    @property
    def _llm_type(self) -> str:
        return "knowledge-subagent-fixture-child"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        del stop, run_manager, kwargs
        results = {msg.name: msg for msg in messages if isinstance(msg, ToolMessage)}
        search = results.get("search_lexical")
        read = results.get("read_evidence")
        question = _last_human(messages)
        if search is None:
            name, args = "search_lexical", {"queries": [question or "合成知识库问题"]}
        elif search.status == "error":
            name, args = "EvidenceDraft", {"gaps": [{
                "item_id": "task", "reason": "service_failure", "missing": "知识库检索暂不可用。",
            }]}
        elif read is None:
            raw = search.content
            if isinstance(raw, list):
                raw = "".join(block.get("text", "") for block in raw if isinstance(block, dict))
            hit = next(iter(json.loads(raw)[0]["hits"]), None)
            if hit is None:
                name, args = "EvidenceDraft", {"gaps": [{
                    "item_id": "task", "reason": "no_match", "missing": "知识库中未找到相关内容。",
                }]}
            else:
                name, args = "read_evidence", {"targets": [{
                    **{key: hit[key] for key in ("canonical_revision_id", "source_revision_id", "chunk_id")},
                    "start": 0, "end": len(TEXT), "quote": TEXT,
                }]}
        else:
            payload = json.loads(read.content)
            evidence_id = payload["items"][0]["primary"]["evidence_id"]
            name, args = "EvidenceDraft", {"items": [{
                "item_id": "task", "claim": TEXT, "value": 12, "unit": "米",
                "evidence_ids": [evidence_id],
            }]}
            if "部分" in question:
                args["gaps"] = [{
                    "item_id": "figure", "reason": "insufficient_evidence", "missing": "合成图片证据缺失。",
                }]
        answer = AIMessage(content="", id=str(uuid4()), tool_calls=[{"id": str(uuid4()), "name": name, "args": args}])
        return ChatResult(generations=[ChatGeneration(message=answer)])


class DeterministicParentModel(DeterministicModel):
    @property
    def _llm_type(self) -> str:
        return "knowledge-subagent-fixture-parent"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        del stop, run_manager, kwargs
        last_user = max(
            (i for i, m in enumerate(messages) if isinstance(m, HumanMessage)),
            default=0,
        )
        messages = messages[last_user:]
        task_result = next(
            (
                message
                for message in reversed(messages)
                if isinstance(message, ToolMessage) and message.name == "task"
            ),
            None,
        )
        if task_result is None:
            if "知识库并发" in _last_human(messages):
                answer = AIMessage(
                    content="",
                    id=str(uuid4()),
                    tool_calls=[
                        {
                            "id": str(uuid4()),
                            "name": "task",
                            "args": {
                                "description": f"知识库并发 {index}",
                                "subagent_type": "knowledge-researcher",
                            },
                        }
                        for index in range(3)
                    ],
                )
            else:
                answer = AIMessage(
                    content="",
                    id=str(uuid4()),
                    tool_calls=[
                        {
                            "id": str(uuid4()),
                            "name": "task",
                            "args": {
                                "description": _last_human(messages)
                                or "研究合成知识库",
                                "subagent_type": "inspector"
                                if "通用检查" in _last_human(messages)
                                else "knowledge-researcher",
                            },
                        }
                    ],
                )
        else:
            replies = []
            for message in messages:
                if not isinstance(message, ToolMessage) or message.name != "task":
                    continue
                reply = str(message.content)
                if reply.startswith("{"):
                    delivery = json.loads(reply)
                    reply = "\n".join(item["claim"] for item in delivery.get("items", ()))
                    if not reply:
                        reply = next(iter(delivery.get("gaps", ())), {}).get("missing", "知识库检索暂不可用。")
                replies.append(reply)
            content = "\n".join(replies)
            answer = AIMessage(content=content, id=str(uuid4()))
        return ChatResult(generations=[ChatGeneration(message=answer)])


fixture_source = SyntheticAuthority()
child: CompiledSubAgent = create_knowledge_researcher(
    model_environment=ModelEnvironment(
        openai_api_key="fixture", deepseek_api_key="fixture"
    ),
    context=KnowledgeResearchContext(thread_id=UUID(int=1), logical_run_id=UUID(int=2)),
    model=DeterministicChildModel(),
    client=fixture_source, engine_factory=fixture_source.engine,
)


@tool
def inspect_material(material: str) -> str:
    """Inspect a synthetic material without a knowledge service."""
    return f"检查返回：{material}；状态正常。"


class InspectorModel(DeterministicChildModel):
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if any(isinstance(message, ToolMessage) for message in messages):
            answer = AIMessage(content="通用检查已完成")
        else:
            answer = AIMessage(
                content=[{"type": "reasoning", "reasoning": "公开检查过程"}],
                tool_calls=[
                    {
                        "id": str(uuid4()),
                        "name": "inspect_material",
                        "args": {"material": "合成木材"},
                    }
                ],
            )
        return ChatResult(generations=[ChatGeneration(message=answer)])


inspector = SubAgent(
    name="inspector",
    description="合成通用检查任务",
    system_prompt="执行真实合成检查工具并报告结果。",
    model=InspectorModel(),
    tools=[inspect_material],
)
agent = create_deep_agent(
    model=DeterministicParentModel(),
    subagents=[child, inspector],
    middleware=[RunActivityMiddleware(effective_run_context=None)],
    system_prompt="确定性合成 fixture：委托 knowledge-researcher 并汇总正式结果。",
).with_config(normalize_run_config(None))


# Browser Server factory adds the production root annotation middleware, without a frontend branch.
from contextlib import asynccontextmanager

from app.agent.run_context import EffectiveRunContext
from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime


@asynccontextmanager
async def server_agent(config: RunnableConfig, runtime: ServerRuntime):
    effective = None
    if runtime.execution_runtime is not None:
        cfg = config.get("configurable", {})
        effective = EffectiveRunContext(
            web_access_enabled=False,
            thread_id=UUID(str(cfg["thread_id"])),
            logical_run_id=UUID(str(cfg["run_id"])),
            workspace_id=UUID(int=1),
            workspace_binding_version=1,
            permission_profile="ask_user",
            permission_profile_revision=1,
            reviewer_route="human",
        )
    scoped_child = create_knowledge_researcher(
        model_environment=ModelEnvironment("fixture", "fixture"),
        context=KnowledgeResearchContext(thread_id=UUID(int=1), logical_run_id=UUID(int=2)),
        model=DeterministicChildModel(),
        client=fixture_source, engine_factory=fixture_source.engine,
        effective_run_context=effective,
    )
    scoped_inspector = {
        **inspector,
        "middleware": [
            RunActivityMiddleware(effective_run_context=effective, scope="task")
        ],
    }
    yield create_deep_agent(
        model=DeterministicParentModel(),
        subagents=[scoped_child, scoped_inspector],
        middleware=[
            RunActivityMiddleware(effective_run_context=effective),
        ],
        system_prompt="合成标准委派测试",
    ).with_config(normalize_run_config(None))
