"""Wire SSE -> production model -> checkpoint -> installed assistant-ui converter."""

import asyncio
import json
import subprocess
from pathlib import Path

import httpx
import openai
import pytest
from langchain_core.messages import HumanMessage, messages_from_dict, messages_to_dict

from app.agent.params.model.deepseek_responses import DeepSeekResponses
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.model.factory import create_model
from tests.fixtures.responses.wire import response_for_request

FIXTURES = Path(__file__).parents[1] / "fixtures" / "responses"
DESKTOP = Path(__file__).resolve().parents[4] / "desktop"


def wire_response(provider, request):
    body = json.loads(request.content)
    assert body["stream"] is True, "reasoning must arrive incrementally"
    if provider != "deepseek":
        assert body["reasoning"]["summary"] == "detailed"
        assert "reasoning_effort" not in body
    family = "deepseek" if provider == "deepseek" else "openai"
    events = json.loads((FIXTURES / f"{family}_reasoning_stream.json").read_text())
    if provider == "terra":
        assert body["model"] == "gpt-6.1-terra"
        for event in events:
            if isinstance(event.get("response"), dict):
                event["response"]["model"] = "gpt-6.1-terra"
    data = "".join(
        f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events
    )
    return httpx.Response(
        200,
        content=data,
        headers={"content-type": "text/event-stream"},
        request=request,
    )


def reasoning_text(message):
    return "".join(
        block.get("reasoning", "")
        or "".join(part.get("text", "") for part in block.get("summary", []))
        for block in message.content
        if isinstance(block, dict) and block.get("type") == "reasoning"
    )


@pytest.mark.parametrize("provider", ["deepseek", "openai", "terra", "knowledge"])
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.asyncio
async def test_wire_reasoning_stream_and_checkpoint_render_in_official_ui(
    monkeypatch, provider, asynchronous
):
    sync_class, async_class = openai.OpenAI, openai.AsyncOpenAI

    def sync_client(**kwargs):
        kwargs["http_client"] = httpx.Client(
            transport=httpx.MockTransport(
                lambda request: wire_response(provider, request)
            )
        )
        return sync_class(**kwargs)

    def async_client(**kwargs):
        kwargs["http_client"] = httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: wire_response(provider, request)
            )
        )
        return async_class(**kwargs)

    monkeypatch.setattr(openai, "OpenAI", sync_client)
    monkeypatch.setattr(openai, "AsyncOpenAI", async_client)
    model_id = {
        "deepseek": "deepseek:deepseek-flash",
        "openai": "openai:gpt-6-luna",
        "terra": "openai:gpt-6.1-terra",
        "knowledge": "openai:gpt-6-luna",
    }[provider]
    model = create_model(
        model_id,
        ModelEnvironment(openai_api_key="synthetic", deepseek_api_key="synthetic"),
    )
    messages = [HumanMessage(content="Check the drawing.")]
    if provider == "knowledge":
        from app.agent.params.subagents.knowledge_researcher.definition import (
            create_luna_research_model,
        )

        model = create_luna_research_model(
            ModelEnvironment(openai_api_key="synthetic", deepseek_api_key="synthetic")
        )
    chunks = (
        [chunk async for chunk in model.astream(messages)]
        if asynchronous
        else list(model.stream(messages))
    )
    visible = [reasoning_text(chunk) for chunk in chunks if reasoning_text(chunk)]
    assert visible == ["Check ", "the drawing."], (
        "reasoning must be observable before completion"
    )
    full = chunks[0]
    for chunk in chunks[1:]:
        full += chunk
    restored = messages_from_dict(json.loads(json.dumps(messages_to_dict([full]))))[0]
    assert reasoning_text(restored) == "Check the drawing."
    assert restored.text == "Verified."
    assert restored.usage_metadata["output_token_details"]["reasoning"] == 4
    script = """
import fs from 'node:fs';
import { convertLangChainContentBlock } from '@assistant-ui/react-langchain/converter';
const message = JSON.parse(fs.readFileSync(0, 'utf8'));
console.log(JSON.stringify(message.content.map(convertLangChainContentBlock).filter(Boolean)));
"""
    rendered = await asyncio.to_thread(
        subprocess.run,
        ["node", "--input-type=module", "-e", script],
        cwd=DESKTOP,
        input=restored.model_dump_json(),
        text=True,
        capture_output=True,
        check=True,
    )
    parts = json.loads(rendered.stdout)
    assert {"type": "reasoning", "text": "Check the drawing."} in parts
    assert {"type": "text", "text": "Verified."} in parts


def test_deepseek_parallel_tool_calls_preserve_arguments_and_reasoning():
    fixture = json.loads(
        (FIXTURES / "deepseek_reasoning_tool_response.json").read_text()
    )
    fixture["output"].append(
        {
            "type": "function_call",
            "id": "fc_2",
            "call_id": "second-call",
            "name": "read_value",
            "arguments": '{"label":"中文"}',
        }
    )
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: response_for_request(request, fixture)
        )
    ) as client:
        model = DeepSeekResponses(
            model="deepseek-flash",
            api_key="synthetic",
            client=openai.OpenAI(api_key="synthetic", http_client=client),
        )
        answer = model.invoke([HumanMessage(content="Inspect both tools.")])
    assert [(c["id"], c["args"]) for c in answer.tool_calls] == [
        ("call_image_1", {}),
        ("second-call", {"label": "中文"}),
    ]
    assert reasoning_text(answer) == "I should inspect the returned image."


@pytest.mark.asyncio
async def test_cancel_closes_deepseek_sdk_stream_before_completion():
    closed = []

    class Wire(httpx.AsyncByteStream):
        async def __aiter__(self):
            events = json.loads(
                (FIXTURES / "deepseek_reasoning_stream.json").read_text()
            )
            for event in events:
                yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode()

        async def aclose(self):
            closed.append(True)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, stream=Wire(), headers={"content-type": "text/event-stream"}
            )
        )
    ) as client:
        model = DeepSeekResponses(
            model="deepseek-flash",
            api_key="synthetic",
            async_client=openai.AsyncOpenAI(api_key="synthetic", http_client=client),
        )
        stream = model.astream([HumanMessage(content="Check.")])
        async for chunk in stream:
            if reasoning_text(chunk):
                break
        await stream.aclose()
        assert closed == [True]


def test_premature_provider_eof_is_an_error():
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, content=b"", headers={"content-type": "text/event-stream"}
            )
        )
    ) as client:
        model = DeepSeekResponses(
            model="deepseek-flash",
            api_key="synthetic",
            client=openai.OpenAI(api_key="synthetic", http_client=client),
        )
        with pytest.raises(ValueError, match="before a terminal event"):
            model.invoke([HumanMessage(content="Check.")])
