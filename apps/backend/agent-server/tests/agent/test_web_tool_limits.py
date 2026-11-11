import asyncio
import gzip
from dataclasses import replace

import httpx
import pytest

from app.agent.params.tools.client import DeepSeekWebClient, WebToolError
from app.agent.params.tools.environment import load_tool_environment
from app.agent.params.tools.schemas import WebFetchInput, WebSearchInput


class StreamingBody(httpx.AsyncByteStream):
    def __init__(self, parts, delay=0, *, delay_first=True):
        self.parts = parts
        self.delay = delay
        self.delay_first = delay_first
        self.closed = False
        self.read_count = 0
        self.started = asyncio.Event()

    async def __aiter__(self):
        self.started.set()
        for index, part in enumerate(self.parts):
            if self.delay and (index > 0 or self.delay_first):
                await asyncio.sleep(self.delay)
            self.read_count += 1
            yield part

    async def aclose(self):
        self.closed = True


async def test_deadline_stream_limit_and_cancel():
    environment = replace(load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"}), web_timeout_seconds=0.035)
    # Emit a chunk before the first suspension: scheduler load may otherwise
    # exhaust the total deadline before even the first delayed chunk arrives.
    slow = StreamingBody([b" "] * 100, delay=0.01, delay_first=False)
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=slow)), trust_env=False) as http:
        with pytest.raises(WebToolError) as error:
            await DeepSeekWebClient(http, environment).search(WebSearchInput(query="API"))
        assert (error.value.category, error.value.outcome) == ("timeout", "unknown")
        assert 0 < slow.read_count < 100 and slow.closed

    pending = StreamingBody([b"wait"], delay=30)
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=pending)), trust_env=False) as http:
        task = asyncio.create_task(DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"})).search(WebSearchInput(query="API")))
        await pending.started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert pending.closed


async def test_large_compressed_fetch_response_is_preserved():
    import json

    content = "中🪵" * 310000
    compressed = gzip.compress(json.dumps({"title": "Page", "content": content}, ensure_ascii=False).encode())
    stream = StreamingBody([compressed])
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=stream, headers={"Content-Encoding": "gzip"})), trust_env=False) as http:
        client = DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"}))
        result = await client.fetch(WebFetchInput(url="https://example.com/"))
    assert result.content == content and stream.closed


async def test_nested_fetch_json_is_a_safe_error_and_closes_stream():
    body = b'{"unused":' + b"[" * 10000 + b"0" + b"]" * 10000 + b',"title":"","content":"page"}'
    stream = StreamingBody([body, b"unread tail"])
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=stream)), trust_env=False) as http:
        client = DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"}))
        with pytest.raises(WebToolError) as error:
            await client.fetch(WebFetchInput(url="https://example.com/"))
    assert (error.value.category, error.value.outcome) == ("invalid_response", "known")
    assert str(error.value) == "invalid_response"
    assert stream.closed and stream.read_count == 2


@pytest.mark.parametrize("exception,outcome,category", [
    (httpx.ConnectTimeout, "not_dispatched", "timeout"),
    (httpx.PoolTimeout, "not_dispatched", "timeout"),
    (httpx.ReadTimeout, "unknown", "timeout"),
    (httpx.ConnectError, "not_dispatched", "upstream_unavailable"),
    (httpx.ReadError, "unknown", "upstream_unavailable"),
])
async def test_transport_outcome_is_not_fabricated(exception, outcome, category):
    def handler(request):
        raise exception("unsafe transport text", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False) as http:
        client = DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"}))
        with pytest.raises(WebToolError) as error:
            await client.search(WebSearchInput(query="API"))
    assert (error.value.category, error.value.outcome) == (category, outcome)
    assert str(error.value) == category
