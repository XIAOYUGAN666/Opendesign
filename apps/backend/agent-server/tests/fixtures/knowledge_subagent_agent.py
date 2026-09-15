"""Deterministic Deep Agents stream fixture; no Qdrant, provider, or billable model calls."""

from __future__ import annotations

import asyncio
import hashlib
import json
from uuid import UUID, uuid4

from deepagents import create_deep_agent
from deepagents.middleware.subagents import CompiledSubAgent
from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.agent.params.middleware.knowledge_citations.middleware import KnowledgeCitationsMiddleware
from app.agent.params.middleware.turn_activity.middleware import TurnActivityMiddleware
from app.agent.params.subagents.knowledge_researcher.middleware import create_knowledge_middleware
from app.agent.params.subagents.knowledge_researcher.client import KnowledgeSearchClientError
from app.agent.params.subagents.knowledge_researcher.prompts import SYSTEM_PROMPT
from app.agent.params.subagents.knowledge_researcher.registry import KnowledgeToolArtifact
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeResearchResult,
    KnowledgeSearchResponse,
    SafeEvidence,
)
from app.agent.params.subagents.knowledge_researcher.scope import KnowledgeResearchContext
from app.agent.params.subagents.knowledge_researcher.tools import create_search_knowledge_tool


SNAPSHOT = "a" * 64
EVIDENCE = SafeEvidence(
    evidence_key="fixture-evidence-1", knowledge_base_id=UUID(int=1),
    knowledge_base_name="合成知识库", document_id=UUID(int=2),
    document_name="合成文档.pdf", version_id=UUID(int=3), point_id=UUID(int=4),
    point_kind="text", page_index=0, excerpt="合成跨度为 12 米。",
    retrieval_branches=("text_dense", "text_sparse", "multimodal_dense"),
)


class SyntheticSearchClient:
    async def search(self, **kwargs: object) -> KnowledgeSearchResponse:
        query = str(kwargs["query"])
        tool_call_id = getattr(kwargs.get("correlation"), "task_tool_call_id", None)
        snapshot = (
            hashlib.sha256(tool_call_id.encode("ascii")).hexdigest()
            if isinstance(tool_call_id, str) else SNAPSHOT
        )
        if "取消" in query:
            # A cancellable fixture window, analogous to the existing Tool Activity fixture.
            await asyncio.sleep(3)
        if "失败" in query:
            raise KnowledgeSearchClientError("qdrant_unavailable")
        no_evidence = "无证据" in query
        partial = "部分" in query
        many = "多证据" in query
        evidence = (
            () if no_evidence else
            tuple(EVIDENCE.model_copy(update={
                "evidence_key": f"fixture-evidence-{index}",
                "point_id": UUID(int=index + 3),
                "excerpt": "合成跨度为 12 米。" + "工程证据ABC-123。" * 18,
            }) for index in range(1, 13)) if many else (EVIDENCE,)
        )
        return KnowledgeSearchResponse(
            status="no_evidence" if no_evidence else "partial" if partial else "success",
            snapshot_id=snapshot,
            resolved_knowledge_base_ids=(UUID(int=1),),
            evidence=evidence, visual_parts=(),
            limitations=("合成图片证据缺失。",) if partial else (),
            diagnostics={
                "candidateCount": len(evidence), "returnedCount": len(evidence),
                "snapshotAttemptCount": 1,
            },
        )


def _last_human(messages: list[BaseMessage]) -> str:
    return next(
        (str(message.content) for message in reversed(messages) if isinstance(message, HumanMessage)),
        "",
    )


class DeterministicChildModel(BaseChatModel):
    @property
    def _llm_type(self) -> str:
        return "knowledge-subagent-fixture-child"

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        del stop, run_manager, kwargs
        tool_result = next(
            (message for message in reversed(messages)
             if isinstance(message, ToolMessage) and message.name == "search_knowledge"),
            None,
        )
        if tool_result is None:
            answer = AIMessage(
                content="", id=str(uuid4()), tool_calls=[{
                    "id": str(uuid4()), "name": "search_knowledge",
                    "args": {"query": _last_human(messages) or "合成知识库问题"},
                }],
            )
        else:
            if tool_result.status == "error":
                result = KnowledgeResearchResult(
                    status="failed", answer="无法验证知识库证据，暂不提供结论。",
                    cited_evidence_ids=(), evidence=(), limitations=("检索未完成。",),
                    termination_reason="retrieval_failed", snapshot_id=None,
                    attempts={"logical_searches": 1, "physical_searches": 2, "model_calls": 2},
                    elapsed_ms=1,
                )
            else:
                artifact = KnowledgeToolArtifact.model_validate(tool_result.artifact)
                no_evidence = not artifact.evidence
                partial = bool(artifact.limitations)
                cited = tuple(f"E{index}" for index in range(1, len(artifact.evidence) + 1))
                result = KnowledgeResearchResult(
                    status="no_evidence" if no_evidence else "partial" if partial else "success",
                    answer=("知识库中未找到可引用的证据，无法给出可靠结论。"
                            if no_evidence else "合成跨度为 12 米 " + " ".join(f"[{item}]" for item in cited) + "。"),
                    cited_evidence_ids=cited,
                    evidence=artifact.evidence,
                    limitations=artifact.limitations if partial else ("没有可引用证据。",) if no_evidence else (),
                    termination_reason="no_evidence" if no_evidence else "completed",
                    snapshot_id=artifact.snapshot_id,
                    attempts={"logical_searches": 1, "physical_searches": 1, "model_calls": 2},
                    elapsed_ms=1,
                )
            answer = AIMessage(
                content="", id=str(uuid4()), tool_calls=[{
                    "id": str(uuid4()), "name": "KnowledgeResearchResult",
                    "args": result.model_dump(mode="json"),
                }],
            )
        return ChatResult(generations=[ChatGeneration(message=answer)])


class DeterministicParentModel(BaseChatModel):
    @property
    def _llm_type(self) -> str:
        return "knowledge-subagent-fixture-parent"

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        del stop, run_manager, kwargs
        task_result = next(
            (message for message in reversed(messages)
             if isinstance(message, ToolMessage) and message.name == "task"),
            None,
        )
        if task_result is None:
            answer = AIMessage(
                content="", id=str(uuid4()), tool_calls=[{
                    "id": str(uuid4()), "name": "task", "args": {
                        "description": _last_human(messages) or "研究合成知识库",
                        "subagent_type": "knowledge-researcher",
                    },
                }],
            )
        else:
            try:
                task = KnowledgeResearchResult.model_validate(json.loads(str(task_result.content)))
            except Exception:
                task = None
            if task is not None and task.status == "partial":
                content = "合成跨度为 12 米 [E1]。限制：合成图片证据缺失。"
            elif task is not None and task.status == "no_evidence":
                content = "知识库中未找到可引用的证据，无法给出可靠结论。"
            elif "错误引用" in _last_human(messages):
                content = "合成跨度为 12 米 [E2]。"
            elif "多证据" in _last_human(messages):
                content = "合成跨度为 12 米 " + " ".join(f"[E{index}]" for index in range(1, 13)) + "。"
            else:
                content = "合成跨度为 12 米 [E1]。"
            answer = AIMessage(content=content, id=str(uuid4()))
        return ChatResult(generations=[ChatGeneration(message=answer)])


search_tool, _disabled_visual_cache = create_search_knowledge_tool(
    client=SyntheticSearchClient(), context=KnowledgeResearchContext()
)
child: CompiledSubAgent = {
    "name": "knowledge-researcher",
    "description": "确定性合成知识库 fixture：只调用 search_knowledge。",
    "runnable": create_agent(
        model=DeterministicChildModel(), tools=[search_tool],
        system_prompt=SYSTEM_PROMPT, middleware=create_knowledge_middleware(),
        response_format=ToolStrategy(KnowledgeResearchResult),
    ),
}
agent = create_deep_agent(
    model=DeterministicParentModel(), subagents=[child],
    middleware=[TurnActivityMiddleware(), KnowledgeCitationsMiddleware()],
    system_prompt="确定性合成 fixture：每轮只委托 knowledge-researcher 一次。",
)
