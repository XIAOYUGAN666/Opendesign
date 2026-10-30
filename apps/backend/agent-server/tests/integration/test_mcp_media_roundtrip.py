from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

import httpx
import pytest
from fastmcp import FastMCP
from fastmcp.utilities.types import Image
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langchain_core.messages import HumanMessage
import openai
from app.agent.params.model.deepseek_responses import DeepSeekResponses
from tests.fixtures.responses.wire import response_for_request
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.params.context_schema.schema import AgentRuntimeContext
from app.agent.params.middleware.tool_media import ToolMediaMiddleware
from app.agent.params.model.environment import ModelEnvironment


MODEL_ENV = ModelEnvironment(openai_api_key="fixture", deepseek_api_key="fixture")
PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    + b"\x00\x00\x00\rIHDR"
    + (1).to_bytes(4, "big")
    + (1).to_bytes(4, "big")
    + b"\x08\x06\x00\x00\x00"
)


def _tool_response(tool_name: str) -> dict[str, Any]:
    return {
        "id": "resp_mcp_tool_call",
        "object": "response",
        "created_at": 1793212800,
        "status": "completed",
        "model": "deepseek-flash",
        "output": [
            {
                "id": "fc_mcp_1",
                "type": "function_call",
                "call_id": "mcp-call-1",
                "name": tool_name,
                "arguments": "{}",
            }
        ],
        "usage": {
            "input_tokens": 4,
            "input_tokens_details": {"cached_tokens": 0},
            "output_tokens": 2,
            "output_tokens_details": {"reasoning_tokens": 0},
            "total_tokens": 6,
        },
        "store": False,
    }


@pytest.mark.asyncio
async def test_official_mcp_adapter_image_reaches_responses_function_output() -> None:
    mcp = FastMCP("media-roundtrip")

    @mcp.tool(annotations={"readOnlyHint": True, "destructiveHint": False})
    def capture_viewport() -> Image:
        """Capture a viewport for visual inspection."""
        return Image(data=PNG_BYTES, format="png")

    requests: list[dict[str, Any]] = []

    async def respond(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        requests.append(payload)
        if len(requests) == 1:
            return response_for_request(request, _tool_response("capture_viewport"))
        return response_for_request(request,
            {
                "id": "resp_mcp_final",
                "object": "response",
                "created_at": 1793212801,
                "status": "completed",
                "model": "deepseek-flash",
                "output": [
                    {
                        "id": "msg_mcp_final",
                        "type": "message",
                        "role": "assistant",
                        "status": "completed",
                        "content": [
                            {
                                "type": "output_text",
                                "text": "I received the viewport image.",
                                "annotations": [],
                            }
                        ],
                    }
                ],
                "usage": {
                    "input_tokens": 8,
                    "input_tokens_details": {"cached_tokens": 0},
                    "output_tokens": 4,
                    "output_tokens_details": {"reasoning_tokens": 0},
                    "total_tokens": 12,
                },
                "store": False,
            }
        )

    async_client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    model = DeepSeekResponses(
        model="deepseek-flash", api_key="synthetic-deepseek-key", max_retries=0,
        async_client=openai.AsyncOpenAI(api_key="synthetic-deepseek-key", base_url="https://api.deepseek.com", http_client=async_client),
    )

    async with MCPAdapter(mcp) as adapter:
        tools = await adapter.list_tools()
        graph = create_agent(
            model=model,
            tools=tools,
            middleware=[ToolMediaMiddleware(MODEL_ENV)],
            checkpointer=InMemorySaver(),
        )
        result = await graph.ainvoke(
            {"messages": [HumanMessage(content="Capture the viewport.")]},
            context=AgentRuntimeContext(model="deepseek:deepseek-flash"),
            config={"configurable": {"thread_id": "mcp-stream-checkpoint"}},
        )

    assert len(requests) == 2
    outputs = [
        item
        for item in requests[1]["input"]
        if item.get("type") == "function_call_output"
    ]
    assert len(outputs) == 1
    assert outputs[0]["call_id"] == "mcp-call-1"
    assert outputs[0]["output"] == [
        {
            "type": "input_image",
            "image_url": "data:image/png;base64," + base64.b64encode(PNG_BYTES).decode(),
        }
    ]
    assert hashlib.sha256(
        base64.b64decode(outputs[0]["output"][0]["image_url"].split(",", 1)[1])
    ).digest() == hashlib.sha256(PNG_BYTES).digest()
    tool_message = next(
        message
        for message in result["messages"]
        if getattr(message, "tool_call_id", None) == "mcp-call-1"
    )
    assert tool_message.status == "success"
    assert result["messages"][-1].content[0]["text"] == "I received the viewport image."
    await async_client.aclose()
