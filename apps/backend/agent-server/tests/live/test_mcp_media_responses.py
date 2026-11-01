"""Opt-in live proof for real Responses model calls with synthetic MCP media."""

from __future__ import annotations

import asyncio
import os
import struct
import zlib

import pytest
from fastmcp import FastMCP
from fastmcp.utilities.types import Image
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.params.context_schema.schema import AgentRuntimeContext
from app.agent.params.middleware.tool_media import ToolMediaMiddleware
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.model.factory import create_model


RUN_LIVE = os.getenv("RUN_MCP_MEDIA_RESPONSES_LIVE") == "1"
if RUN_LIVE:
    required_credentials = tuple(
        name
        for name in ("OPENAI_API_KEY", "DEEPSEEK_API_KEY")
        if not os.getenv(name, "").strip()
    )
    if required_credentials:
        raise pytest.UsageError(
            "live MCP media probes require configured model credentials: "
            + ", ".join(required_credentials)
        )

pytestmark = pytest.mark.skipif(
    not RUN_LIVE,
    reason="set RUN_MCP_MEDIA_RESPONSES_LIVE=1 to make synthetic model calls",
)


def _chunk(kind: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + kind
        + payload
        + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
    )


def _red_square_scene() -> bytes:
    """Create a PNG with one red square at top-left on a white background."""

    width = height = 64
    pixels = bytearray()
    for y in range(height):
        pixels.append(0)
        for x in range(width):
            pixels.extend((230, 20, 30) if x < 20 and y < 20 else (255, 255, 255))
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(bytes(pixels)))
        + _chunk(b"IEND", b"")
    )


def _media_server() -> FastMCP:
    server = FastMCP("synthetic-media")

    @server.tool(annotations={"readOnlyHint": True, "destructiveHint": False})
    def capture_viewport() -> Image:
        """Return a synthetic viewport image for visual inspection."""

        return Image(data=_red_square_scene(), format="png")

    return server


def _environment() -> ModelEnvironment:
    return ModelEnvironment(
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", ""),
    )


@pytest.mark.asyncio(loop_scope="module")
@pytest.mark.parametrize(
    "model_id",
    ["openai:gpt-6-luna", "openai:gpt-6.1-terra", "deepseek:deepseek-flash"],
)
async def test_live_model_reads_an_image_returned_by_mcp(model_id: str) -> None:
    """Exercise the real graph, MCP adapter, image tool result, and Responses call."""

    environment = _environment()
    server = _media_server()
    async with MCPAdapter(server) as adapter:
        tools = await adapter.list_tools()
        graph = create_agent(
            model=create_model(model_id, environment),
            tools=tools,
            system_prompt=(
                "You must call capture_viewport exactly once before answering. "
                "Use the returned image to identify the square's color and position."
            ),
            middleware=[ToolMediaMiddleware(environment)],
        )
        async with asyncio.timeout(120):
            result = await graph.ainvoke(
                {
                    "messages": [
                        HumanMessage(
                            content=(
                                "Inspect the viewport. Return exactly the square color "
                                "and whether it is at top-left or bottom-right."
                            )
                        )
                    ]
                },
                context=AgentRuntimeContext(model=model_id),
            )

    tool_messages = [
        message
        for message in result["messages"]
        if isinstance(message, ToolMessage)
    ]
    assert any(message.status == "success" for message in tool_messages), [message.status for message in tool_messages]
    final_answer = result["messages"][-1].text.lower()
    assert "red" in final_answer
    assert "top-left" in final_answer or "top left" in final_answer


@pytest.mark.asyncio(loop_scope="module")
async def test_live_deepseek_pro_completes_a_responses_text_tool_round_trip() -> None:
    """Verify Pro's Responses text-tool path without claiming image support."""

    environment = _environment()
    server = FastMCP("synthetic-text-tool")

    @server.tool(annotations={"readOnlyHint": True, "destructiveHint": False})
    def read_fixture_value() -> str:
        """Read a fixed synthetic value."""

        return "Synthetic value: cobalt-731."

    async with MCPAdapter(server) as adapter:
        graph = create_agent(
            model=create_model("deepseek:deepseek-v4-pro", environment),
            tools=await adapter.list_tools(),
            system_prompt="Call read_fixture_value once and report its value.",
        )
        async with asyncio.timeout(120):
            result = await graph.ainvoke(
                {"messages": [HumanMessage(content="Read the fixture value.")]},
                context=AgentRuntimeContext(model="deepseek:deepseek-v4-pro"),
            )

    tool_messages = [
        message
        for message in result["messages"]
        if isinstance(message, ToolMessage)
    ]
    assert any(message.status == "success" for message in tool_messages), [message.status for message in tool_messages]
    assert "cobalt-731" in result["messages"][-1].text


@pytest.mark.asyncio(loop_scope="module")
@pytest.mark.parametrize(
    "model_id",
    [
        "openai:gpt-6-luna",
        "openai:gpt-6.1-terra",
        "deepseek:deepseek-flash",
        "deepseek:deepseek-v4-pro",
    ],
)
async def test_live_responses_reasoning_stream_and_checkpoint(model_id: str) -> None:
    model = create_model(model_id, _environment())
    if model_id.startswith("openai:"):
        model = model.bind(reasoning={"effort": "high", "summary": "detailed"})
    else:
        model = model.bind(reasoning_effort="high")
    graph = create_agent(model=model, tools=[], checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": f"reasoning-live-{model_id}"}}
    chunks = []
    async with asyncio.timeout(180):
        async for mode, value in graph.astream(
            {"messages": [HumanMessage(content=(
                "Find and verify the shortest Hamiltonian tour starting at A for the symmetric distances "
                "AB=12 AC=7 AD=18 AE=13 AF=9 BC=14 BD=8 BE=16 BF=11 CD=10 CE=6 CF=15 DE=17 DF=5 EF=19. "
                "Work carefully, enumerate valid competitors internally, return the best tour and total length."
            ))]}, config=config, stream_mode=["messages", "values"],
        ):
            if mode == "messages":
                message, _ = value
                for block in message.content:
                    if isinstance(block, dict) and block.get("type") == "reasoning":
                        text = block.get("reasoning", "") or "".join(p.get("text", "") for p in block.get("summary", []))
                        if text:
                            chunks.append(text)
    state = await graph.aget_state(config)
    answer = state.values["messages"][-1]
    visible = "".join(
        block.get("reasoning", "") or "".join(p.get("text", "") for p in block.get("summary", []))
        for block in answer.content if isinstance(block, dict) and block.get("type") == "reasoning"
    )
    assert len(chunks) > 1, "Provider must emit visible reasoning before the final answer"
    assert "".join(chunks) == visible
    assert answer.text
    assert answer.usage_metadata["output_token_details"]["reasoning"] > 0
