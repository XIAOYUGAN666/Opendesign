from __future__ import annotations

import base64
import asyncio
import logging
from types import SimpleNamespace

import pytest
from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import PrivateAttr

from app.agent.params.context_schema.schema import AgentRuntimeContext
from app.agent.params.middleware.tool_media import (
    ToolMediaMiddleware,
    project_tool_media,
)
from app.agent.params.model.environment import ModelEnvironment
from app.attachments.media_results import MediaDeliveryArtifactV1


MODEL_ENV = ModelEnvironment(openai_api_key="fixture", deepseek_api_key="fixture")
PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    + b"\x00\x00\x00\rIHDR"
    + (1).to_bytes(4, "big")
    + (1).to_bytes(4, "big")
    + b"\x08\x06\x00\x00\x00"
)
IMAGE_BLOCK = {
    "type": "image",
    "data": base64.b64encode(PNG_BYTES).decode("ascii"),
    "mimeType": "image/png",
}


def test_tool_image_delivery_failure_keeps_original_and_returns_standard_error() -> None:
    original_content = [
        "Viewport captured.",
        IMAGE_BLOCK,
        {"type": "text", "text": "Perspective view."},
    ]
    original_artifact = {"source": "mcp", "id": "capture-1"}
    message = ToolMessage(
        content=original_content,
        artifact=original_artifact,
        tool_call_id="capture-call",
    )
    request = SimpleNamespace(
        runtime=SimpleNamespace(
            context=AgentRuntimeContext(model="deepseek:deepseek-v4-pro")
        )
    )

    async def execute(_request):
        return message

    result = asyncio.run(
        ToolMediaMiddleware(MODEL_ENV).awrap_tool_call(request, execute)
    )

    assert result.status == "error"
    assert result.tool_call_id == "capture-call"
    assert result.content[0] == original_content[0]
    assert result.content[2] == original_content[2]
    assert result.content[1]["type"] == "text"
    assert "not support images returned by tools" in result.content[1]["text"]
    assert IMAGE_BLOCK not in result.content
    assert message.content == original_content
    artifact = MediaDeliveryArtifactV1.model_validate(result.artifact)
    assert artifact.original_content == original_content
    assert artifact.original_artifact == original_artifact
    assert artifact.failures[0].media_index == 1
    assert artifact.failures[0].code == "unsupported_media"
    assert artifact.phase == "tool_media_delivery"


def test_unsupported_tool_pdf_is_reported_without_projecting_its_encoded_bytes() -> None:
    pdf_bytes = b"%PDF-1.7 synthetic fixture"
    pdf_block = {
        "type": "file",
        "mime_type": "application/pdf",
        "base64": base64.b64encode(pdf_bytes).decode("ascii"),
    }
    message = ToolMessage(
        content=["Report generated.", pdf_block],
        tool_call_id="report-call",
    )
    request = SimpleNamespace(
        runtime=SimpleNamespace(
            context=AgentRuntimeContext(model="deepseek:deepseek-v4-pro")
        )
    )

    async def execute(_request):
        return message

    result = asyncio.run(
        ToolMediaMiddleware(MODEL_ENV).awrap_tool_call(request, execute)
    )

    assert result.status == "error"
    assert result.content[0] == "Report generated."
    assert result.content[1]["type"] == "text"
    assert pdf_block["base64"] not in result.content[1]["text"]
    artifact = MediaDeliveryArtifactV1.model_validate(result.artifact)
    assert artifact.original_content == ["Report generated.", pdf_block]


def test_supported_flash_image_remains_standard_and_is_not_wrapped() -> None:
    model = ChatOpenAI(
        model="deepseek-flash",
        api_key="fixture",
        base_url="https://api.deepseek.com",
        use_responses_api=True,
    )
    original = ToolMessage(
        content=[IMAGE_BLOCK], tool_call_id="capture-call", artifact={"keep": True}
    )

    projected, failures = project_tool_media(original, model=model)

    assert failures == ()
    assert projected is original
    assert projected.content == [IMAGE_BLOCK]


@pytest.mark.asyncio
async def test_model_projection_is_request_local_and_preserves_existing_artifact() -> None:
    original = ToolMessage(
        content=[IMAGE_BLOCK],
        artifact={"origin": "mcp"},
        tool_call_id="capture-call",
    )
    model = ChatOpenAI(
        model="deepseek-v4-pro",
        api_key="fixture",
        base_url="https://api.deepseek.com",
        use_responses_api=True,
    )
    request = SimpleNamespace(messages=[original], model=model)
    request.override = lambda **kwargs: SimpleNamespace(**kwargs)

    async def observe(request):
        return request

    projected_request = await ToolMediaMiddleware(MODEL_ENV).awrap_model_call(
        request, observe
    )

    projected = projected_request.messages[0]
    assert projected is not original
    assert projected.content[0]["type"] == "text"
    assert projected.artifact == original.artifact
    assert projected.artifact == original.artifact
    assert original.content == [IMAGE_BLOCK]


@pytest.mark.asyncio
async def test_agent_receives_media_delivery_error_and_continues_with_next_tool() -> None:
    seen_tool_error: ToolMessage | None = None
    finish_calls = 0

    @tool
    def capture_viewport() -> list[dict[str, str]]:
        """Capture a perspective viewport image."""
        return [IMAGE_BLOCK]

    @tool
    def finish_work() -> str:
        """Finish a harmless follow-up operation."""
        nonlocal finish_calls
        finish_calls += 1
        return "done"

    class StepModel(BaseChatModel):
        _calls: int = PrivateAttr(default=0)

        @property
        def _llm_type(self) -> str:
            return "tool-media-test"

        def bind_tools(self, tools, **kwargs):
            del tools, kwargs
            return self

        def _generate(self, messages, **kwargs):
            del kwargs
            self._calls += 1
            if self._calls == 1:
                answer = AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "capture_viewport",
                            "args": {},
                            "id": "capture-call",
                            "type": "tool_call",
                        }
                    ],
                )
            elif self._calls == 2:
                nonlocal seen_tool_error
                seen_tool_error = next(
                    message
                    for message in reversed(messages)
                    if isinstance(message, ToolMessage)
                )
                answer = AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "finish_work",
                            "args": {},
                            "id": "finish-call",
                            "type": "tool_call",
                        }
                    ],
                )
            else:
                answer = AIMessage(content="The capture completed and I continued.")
            return ChatResult(generations=[ChatGeneration(message=answer)])

        async def _agenerate(self, messages, **kwargs):
            return self._generate(messages, **kwargs)

    graph = create_agent(
        model=StepModel(),
        tools=[capture_viewport, finish_work],
        middleware=[ToolMediaMiddleware(MODEL_ENV)],
    )

    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="Capture a view and continue.")]},
        context=AgentRuntimeContext(model="deepseek:deepseek-v4-pro"),
    )

    assert seen_tool_error is not None
    assert seen_tool_error.status == "error"
    assert "not support images returned by tools" in str(seen_tool_error.content)
    assert IMAGE_BLOCK["data"] not in str(seen_tool_error.content)
    assert finish_calls == 1
    assert result["messages"][-1].content == "The capture completed and I continued."
