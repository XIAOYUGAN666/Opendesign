"""Opt-in billable Luna probe with synthetic text/image and structured tool use."""

import base64
import os
import struct
import zlib
from uuid import UUID

import pytest
from app.agent.params.model import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher import definition
from app.agent.params.subagents.knowledge_researcher.definition import (
    create_luna_research_model,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeSearchResponse,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
)
from app.agent.params.subagents.knowledge_researcher.visuals import (
    KnowledgeVisualScopeMiddleware,
    private_visual_session,
)
from app.agent.params.system_prompt import create_system_prompt_param
from deepagents import create_deep_agent
from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ModelRetryMiddleware,
    ToolCallLimitMiddleware,
)
from langchain.agents.structured_output import ToolStrategy
from langchain.tools import tool
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel
from tests.fixtures.knowledge_subagent_agent import (
    DeterministicParentModel,
    SyntheticSearchClient,
)

RUN_LIVE = os.getenv("RUN_KNOWLEDGE_RESEARCHER_LUNA_LIVE_TESTS") == "1"
HAS_CREDENTIAL = bool(os.getenv("OPENAI_API_KEY"))
if RUN_LIVE and not HAS_CREDENTIAL:
    raise pytest.UsageError("Luna live probe requested but OPENAI_API_KEY is missing")

pytestmark = [
    pytest.mark.live_luna,
    pytest.mark.skipif(
        not (RUN_LIVE and HAS_CREDENTIAL),
        reason="set RUN_KNOWLEDGE_RESEARCHER_LUNA_LIVE_TESTS=1 and OPENAI_API_KEY for the billable synthetic probe",
    ),
]


class LunaProbeResult(BaseModel):
    evidence: str
    visual_observed: bool


@pytest.mark.asyncio
async def test_real_luna_child_streams_through_parent_task_and_grounding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class SyntheticTextClient:
        async def search(self, **_kwargs: object) -> KnowledgeSearchResponse:
            return KnowledgeSearchResponse.model_validate(
                {
                    "status": "success",
                    "snapshotId": "b" * 64,
                    "resolvedKnowledgeBaseIds": [str(UUID(int=1))],
                    "evidence": [
                        {
                            "evidenceKey": "synthetic-span",
                            "knowledgeBaseId": str(UUID(int=1)),
                            "knowledgeBaseName": "合成库",
                            "documentId": str(UUID(int=2)),
                            "documentName": "合成规范.pdf",
                            "versionId": str(UUID(int=3)),
                            "pointId": str(UUID(int=4)),
                            "pointKind": "text",
                            "excerpt": "合成跨度为 12 米。",
                            "hasVisual": False,
                        }
                    ],
                    "visualParts": [],
                    "limitations": [],
                    "diagnostics": {
                        "candidateCount": 1,
                        "returnedCount": 1,
                        "snapshotAttemptCount": 1,
                    },
                }
            )

    monkeypatch.setattr(definition, "KnowledgeSearchClient", SyntheticTextClient)
    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment(
            openai_api_key=os.environ["OPENAI_API_KEY"],
            deepseek_api_key="",
        ),
        context=KnowledgeResearchContext(),
    )
    parent = create_deep_agent(
        model=DeterministicParentModel(),
        subagents=[child],
        middleware=[
            KnowledgeVisualScopeMiddleware(knowledge_subagent_name=child["name"])
        ],
        system_prompt="合成测试：委托 knowledge-researcher 一次，然后用真实 task 证据回答。",
    )
    updates = [
        update
        async for update in parent.astream(
            {"messages": [HumanMessage(content="合成跨度是多少？")]},
            stream_mode="updates",
            subgraphs=True,
        )
    ]
    assert any(
        namespace and namespace[0].startswith("tools:") for namespace, _ in updates
    )
    result = await parent.ainvoke(
        {"messages": [HumanMessage(content="合成跨度是多少？")]}
    )
    task = next(
        message
        for message in result["messages"]
        if isinstance(message, ToolMessage) and message.name == "task"
    )
    task_body = task.text
    assert "12" in task_body
    assert not any(item.get("name") == "sources" for item in result.get("ui", ()))


@pytest.mark.asyncio
async def test_real_luna_parent_routes_knowledge_base_question_to_real_luna_child(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class StableSyntheticSearchClient(SyntheticSearchClient):
        async def search(self, **kwargs: object) -> KnowledgeSearchResponse:
            # The fixture's "失败" control marker must not be triggered by a
            # natural-language search formulation from a live model.
            return await super().search(**{**kwargs, "query": "synthetic bridge span"})

    monkeypatch.setattr(
        definition, "KnowledgeSearchClient", StableSyntheticSearchClient
    )
    environment = ModelEnvironment(
        openai_api_key=os.environ["OPENAI_API_KEY"],
        deepseek_api_key="",
    )
    child = definition.create_knowledge_researcher(
        model_environment=environment,
        context=KnowledgeResearchContext(),
    )
    parent = create_deep_agent(
        model=definition.create_luna_research_model(environment),
        subagents=[child],
        middleware=[
            ToolCallLimitMiddleware(
                tool_name="task", run_limit=1, exit_behavior="continue"
            ),
            KnowledgeVisualScopeMiddleware(knowledge_subagent_name=child["name"]),
            ModelRetryMiddleware(max_retries=2, on_failure="continue"),
            ModelCallLimitMiddleware(run_limit=8, exit_behavior="end"),
        ],
        system_prompt=create_system_prompt_param(),
    )
    result = await parent.ainvoke(
        {
            "messages": [
                HumanMessage(
                    content=(
                        "请根据已上传的合成知识库文档回答跨度是多少，必须查知识库并给出引用。"
                    )
                )
            ],
        }
    )
    assert any(
        call.get("name") == "task"
        and call.get("args", {}).get("subagent_type") == "knowledge-researcher"
        for message in result["messages"]
        for call in getattr(message, "tool_calls", ())
    )
    assert any(
        isinstance(message, ToolMessage) and message.name == "task"
        for message in result["messages"]
    )
    task = next(
        message
        for message in result["messages"]
        if isinstance(message, ToolMessage) and message.name == "task"
    )
    task_body = task.text
    assert "12" in task_body
    assert task_body.strip()
    assert not any(item.get("name") == "sources" for item in result.get("ui", ()))


def _synthetic_png() -> bytes:
    """Make a complete non-sensitive 64x64 RGB PNG with stdlib CRC chunks."""

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
        )

    rows = (b"\x00" + b"\x20\x70\xc0" * 64) * 64
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


@pytest.mark.asyncio
async def test_luna_uses_tool_and_standard_image_block(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    calls: list[str] = []

    @tool
    def synthetic_evidence(query: str) -> str:
        """Read one synthetic engineering evidence sentence."""
        calls.append(query)
        return "The synthetic span is 12 metres."

    # Complete 64x64 synthetic PNG; no user document or sensitive data is sent.
    pixel = _synthetic_png()
    agent = create_agent(
        model=create_luna_research_model(
            ModelEnvironment(
                openai_api_key=os.environ["OPENAI_API_KEY"], deepseek_api_key=""
            ),
        ),
        tools=[synthetic_evidence],
        response_format=ToolStrategy(LunaProbeResult),
        system_prompt=(
            "Call synthetic_evidence once. Inspect the attached synthetic image. "
            "Then return structured evidence and whether an image was present."
        ),
    )
    result = await agent.ainvoke(
        {
            "messages": [
                HumanMessage(
                    content=[
                        {
                            "type": "text",
                            "text": "Check the synthetic span and attached image.",
                        },
                        {
                            "type": "image",
                            "base64": base64.b64encode(pixel).decode("ascii"),
                            "mime_type": "image/png",
                        },
                    ]
                )
            ]
        }
    )
    assert len(calls) == 1
    assert isinstance(result["structured_response"], LunaProbeResult)
    assert result["structured_response"].visual_observed


@pytest.mark.asyncio
async def test_luna_child_receives_ephemeral_retrieved_image_without_trace_bytes(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    png = _synthetic_png()
    encoded = base64.b64encode(png).decode("ascii")

    class SyntheticVisualClient:
        async def search(self, **_kwargs: object) -> KnowledgeSearchResponse:
            return KnowledgeSearchResponse.model_validate(
                {
                    "status": "success",
                    "snapshotId": "a" * 64,
                    "resolvedKnowledgeBaseIds": [str(UUID(int=1))],
                    "evidence": [
                        {
                            "evidenceKey": "blue-square",
                            "knowledgeBaseId": str(UUID(int=1)),
                            "knowledgeBaseName": "合成库",
                            "documentId": str(UUID(int=2)),
                            "documentName": "合成蓝色方块.png",
                            "versionId": str(UUID(int=3)),
                            "pointId": str(UUID(int=4)),
                            "pointKind": "image",
                            "excerpt": "合成图片为蓝色方块。",
                            "mimeType": "image/png",
                            "hasVisual": True,
                        }
                    ],
                    "visualParts": [
                        {
                            "evidenceKey": "blue-square",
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

    monkeypatch.setattr(definition, "KnowledgeSearchClient", SyntheticVisualClient)
    saver = InMemorySaver()
    monkeypatch.setattr(
        definition,
        "create_agent",
        lambda **kwargs: create_agent(**kwargs, checkpointer=saver),
    )
    # Explicit parent callbacks simulate the pinned task tracing inheritance.
    spans: list[str] = []

    class SpanCapture(BaseCallbackHandler):
        def on_chain_start(self, serialized, inputs, **kwargs):
            spans.append(str(inputs))

        def on_chat_model_start(self, serialized, messages, **kwargs):
            spans.append(str(messages))

        def on_tool_end(self, output, **kwargs):
            spans.append(str(output))

        def on_chain_end(self, outputs, **kwargs):
            spans.append(str(outputs))

    child = definition.create_knowledge_researcher(
        model_environment=ModelEnvironment(
            openai_api_key=os.environ["OPENAI_API_KEY"],
            deepseek_api_key="",
        ),
        context=KnowledgeResearchContext(),
    )
    graph = child["runnable"]
    with private_visual_session():
        result = await graph.ainvoke(
            {
                "messages": [
                    HumanMessage(content="只查知识库：合成图片是什么颜色？请引用证据。")
                ]
            },
            config={
                "callbacks": [SpanCapture()],
                "configurable": {"thread_id": "luna-visual-synthetic-live"},
            },
        )
    ai_shapes = [
        (
            type(message.content).__name__,
            [block.get("type") for block in message.content if isinstance(block, dict)]
            if isinstance(message.content, list)
            else [],
            encoded in str(message.content),
            len(message.text),
            len(message.tool_calls),
        )
        for message in result["messages"]
        if isinstance(message, AIMessage)
    ]
    assert encoded not in str(result), ai_shapes
    checkpoint = saver.get_tuple(
        {"configurable": {"thread_id": "luna-visual-synthetic-live"}}
    )
    assert checkpoint is not None
    assert encoded not in str(checkpoint.checkpoint)
    assert encoded not in str(saver.storage)
    assert "structured_response" not in result
    assert "蓝" in result["messages"][-1].text
    assert encoded not in str(result)
    assert encoded not in "\n".join(spans)
