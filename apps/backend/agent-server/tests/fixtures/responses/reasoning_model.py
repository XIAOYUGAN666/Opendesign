"""Real production model classes over a delayed synthetic Responses HTTP stream."""

import asyncio
import json
from pathlib import Path

import httpx
import openai
from langchain_openai import ChatOpenAI

from app.agent.params.model.catalog import MODEL_INIT_KWARGS
from app.agent.params.model.deepseek_responses import DeepSeekResponses


class ReasoningWire(httpx.AsyncByteStream):
    def __init__(self, events):
        self.events = events

    async def __aiter__(self):
        for event in self.events:
            if event["type"] in {
                "response.reasoning_text.delta",
                "response.reasoning_summary_text.delta",
            }:
                await asyncio.sleep(0.5)
            if event["type"] == "response.output_text.delta":
                await asyncio.sleep(2)
            yield f"event: {event['type']}\ndata: {json.dumps(event)}\n\n".encode()


async def invoke_reasoning_wire(provider: str, response_id: str, messages):
    events = json.loads(
        (Path(__file__).parent / f"{provider}_reasoning_stream.json").read_text()
    )
    for event in events:
        if "response" in event:
            event["response"]["id"] = response_id

    async def respond(request):
        assert json.loads(request.content)["stream"] is True
        return httpx.Response(
            200,
            stream=ReasoningWire(events),
            headers={"content-type": "text/event-stream"},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        if provider == "deepseek":
            model = DeepSeekResponses(
                model="deepseek-flash",
                api_key="synthetic",
                async_client=openai.AsyncOpenAI(
                    api_key="synthetic",
                    base_url="https://api.deepseek.com",
                    http_client=client,
                ),
            )
        else:
            model = ChatOpenAI(
                model="gpt-6-luna",
                api_key="synthetic",
                http_async_client=client,
                **MODEL_INIT_KWARGS["openai:gpt-6-luna"],
            )
        try:
            return await model.ainvoke(messages)
        finally:
            if provider == "deepseek":
                model.client.close()
                await model.async_client.close()
            else:
                model.root_client.close()
                await model.root_async_client.close()
