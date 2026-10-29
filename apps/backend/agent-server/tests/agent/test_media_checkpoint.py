from __future__ import annotations

import base64

import pytest
from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import PrivateAttr

from app.agent.params.context_schema.schema import AgentRuntimeContext
from app.agent.params.middleware.tool_media import ToolMediaMiddleware
from app.agent.params.model.environment import ModelEnvironment
from app.attachments.media_results import MediaDeliveryArtifactV1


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
    "mime_type": "image/png",
}


@pytest.mark.asyncio
async def test_media_delivery_error_and_original_survive_checkpoint_without_tool_replay() -> None:
    capture_calls = 0

    @tool
    def capture_viewport() -> list[dict[str, str]]:
        """Capture a viewport image."""
        nonlocal capture_calls
        capture_calls += 1
        return [IMAGE_BLOCK]

    class StepModel(BaseChatModel):
        _calls: int = PrivateAttr(default=0)

        @property
        def _llm_type(self) -> str:
            return "media-checkpoint-test"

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
            else:
                answer = AIMessage(content="Continued after reporting image delivery status.")
            return ChatResult(generations=[ChatGeneration(message=answer)])

        async def _agenerate(self, messages, **kwargs):
            return self._generate(messages, **kwargs)

    checkpointer = InMemorySaver()
    graph = create_agent(
        model=StepModel(),
        tools=[capture_viewport],
        middleware=[
            ToolMediaMiddleware(
                ModelEnvironment(openai_api_key="fixture", deepseek_api_key="fixture")
            )
        ],
        checkpointer=checkpointer,
    )
    config = {"configurable": {"thread_id": "media-checkpoint-thread"}}
    context = AgentRuntimeContext(model="deepseek:deepseek-v4-pro")

    await graph.ainvoke(
        {"messages": [HumanMessage(content="Capture a perspective view.")]},
        config=config,
        context=context,
    )
    checkpoint = await graph.aget_state(config)
    tool_message = next(
        message
        for message in checkpoint.values["messages"]
        if isinstance(message, ToolMessage)
    )

    assert tool_message.status == "error"
    artifact = MediaDeliveryArtifactV1.model_validate(tool_message.artifact)
    assert artifact.original_content == [IMAGE_BLOCK]
    assert artifact.failures[0].media_index == 0
    assert capture_calls == 1

    await graph.ainvoke(
        {"messages": [HumanMessage(content="Continue with the same work.")]},
        config=config,
        context=context,
    )
    resumed = await graph.aget_state(config)
    restored = next(
        message
        for message in resumed.values["messages"]
        if isinstance(message, ToolMessage)
    )
    assert restored.tool_call_id == "capture-call"
    assert restored.status == "error"
    assert MediaDeliveryArtifactV1.model_validate(restored.artifact) == artifact
    assert capture_calls == 1
