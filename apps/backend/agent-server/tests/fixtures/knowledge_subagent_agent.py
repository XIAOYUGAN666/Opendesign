"""Deterministic Deep Agents stream fixture; no Qdrant, provider, or billable model calls."""

from __future__ import annotations

import asyncio
import hashlib
from uuid import UUID, uuid4

import httpx
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.definition import (
    create_knowledge_researcher,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeSearchResponse,
    SafeEvidence,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
)
from app.agent.params.subagents.knowledge_researcher.visuals import (
    KnowledgeVisualScopeMiddleware,
)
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

SNAPSHOT = "a" * 64
EVIDENCE = SafeEvidence(
    evidence_key="fixture-evidence-1",
    knowledge_base_id=UUID(int=1),
    knowledge_base_name="合成知识库",
    document_id=UUID(int=2),
    document_name="合成文档.pdf",
    version_id=UUID(int=3),
    point_id=UUID(int=4),
    point_kind="text",
    page_index=0,
    excerpt="合成跨度为 12 米。",
    retrieval_branches=("text_dense", "text_sparse", "multimodal_dense"),
)


class SyntheticSearchClient:
    async def search(self, **kwargs: object) -> KnowledgeSearchResponse:
        query = str(kwargs["query"])
        tool_call_id = getattr(kwargs.get("correlation"), "search_tool_call_id", None)
        snapshot = (
            hashlib.sha256(tool_call_id.encode("ascii")).hexdigest()
            if isinstance(tool_call_id, str)
            else SNAPSHOT
        )
        if "取消" in query:
            # A cancellable fixture window, analogous to the existing Tool Activity fixture.
            await asyncio.sleep(3)
        elif "执行过程" in query:
            # Hold the synthetic business response until the browser driver
            # has inspected the running native tool. No SSE timing shim.
            async with httpx.AsyncClient(timeout=25) as http:
                response = await http.get(
                    "http://127.0.0.1:8124/__fixture__/knowledge-response",
                    headers={"Authorization": "Bearer " + "e" * 64},
                )
                response.raise_for_status()
        if "失败" in query:
            raise KnowledgeSearchClientError("qdrant_unavailable")
        no_evidence = "无证据" in query
        partial = "部分" in query
        many = "多证据" in query
        evidence = (
            ()
            if no_evidence
            else tuple(
                EVIDENCE.model_copy(
                    update={
                        "evidence_key": f"fixture-evidence-{index}",
                        "point_id": UUID(int=index + 3),
                        "excerpt": "合成跨度为 12 米。" + "工程证据ABC-123。" * 18,
                    }
                )
                for index in range(1, 13)
            )
            if many
            else (EVIDENCE,)
        )
        return KnowledgeSearchResponse(
            status="no_evidence"
            if no_evidence
            else "partial"
            if partial
            else "success",
            snapshot_id=snapshot,
            resolved_knowledge_base_ids=(UUID(int=1),),
            evidence=evidence,
            visual_parts=(),
            limitations=("合成图片证据缺失。",) if partial else (),
            diagnostics={
                "candidateCount": len(evidence),
                "returnedCount": len(evidence),
                "snapshotAttemptCount": 1,
            },
        )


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
        tool_result = next(
            (
                message
                for message in reversed(messages)
                if isinstance(message, ToolMessage)
                and message.name == "search_knowledge"
            ),
            None,
        )
        if tool_result is None:
            answer = AIMessage(
                content="",
                id=str(uuid4()),
                tool_calls=[
                    {
                        "id": str(uuid4()),
                        "name": "search_knowledge",
                        "args": {"query": _last_human(messages) or "合成知识库问题"},
                    }
                ],
            )
        else:
            answer = AIMessage(
                content=(
                    "知识库检索暂不可用。"
                    if tool_result.status == "error"
                    else "合成跨度为 12 米。"
                    if "12" in str(tool_result.content)
                    else "知识库中未找到相关内容。"
                ),
                id=str(uuid4()),
            )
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
            content = "\n".join(
                str(message.content)
                for message in messages
                if isinstance(message, ToolMessage) and message.name == "task"
            )
            answer = AIMessage(content=content, id=str(uuid4()))
        return ChatResult(generations=[ChatGeneration(message=answer)])


child: CompiledSubAgent = create_knowledge_researcher(
    model_environment=ModelEnvironment(
        openai_api_key="fixture", deepseek_api_key="fixture"
    ),
    context=KnowledgeResearchContext(),
    model=DeterministicChildModel(),
    client=SyntheticSearchClient(),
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
    middleware=[KnowledgeVisualScopeMiddleware(knowledge_subagent_name=child["name"])],
    system_prompt="确定性合成 fixture：委托 knowledge-researcher 并汇总正式结果。",
).with_config(normalize_run_config(None))


# Browser Server factory adds the production root annotation middleware, without a frontend branch.
from contextlib import asynccontextmanager

from app.agent.params.middleware.run_activity import RunActivityMiddleware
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
        context=KnowledgeResearchContext(),
        model=DeterministicChildModel(),
        client=SyntheticSearchClient(),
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
            KnowledgeVisualScopeMiddleware(knowledge_subagent_name=child["name"]),
        ],
        system_prompt="合成标准委派测试",
    ).with_config(normalize_run_config(None))
