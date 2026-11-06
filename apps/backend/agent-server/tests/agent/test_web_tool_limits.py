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

    large = StreamingBody([b"x" * (1024 * 1024), b"x" * (1024 * 1024), b"x", b"unread"])
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=large)), trust_env=False) as http:
        with pytest.raises(WebToolError) as error:
            await DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"})).search(WebSearchInput(query="API"))
        assert (error.value.category, error.value.outcome) == ("response_too_large", "known")
        assert large.read_count == 3 and large.closed

    pending = StreamingBody([b"wait"], delay=30)
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=pending)), trust_env=False) as http:
        task = asyncio.create_task(DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"})).search(WebSearchInput(query="API")))
        await pending.started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert pending.closed


async def test_decoded_response_and_markdown_utf8_budgets():
    compressed = gzip.compress(b" " * (2 * 1024 * 1024 + 1))
    stream = StreamingBody([compressed])
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=stream, headers={"Content-Encoding": "gzip"})), trust_env=False) as http:
        client = DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"}))
        with pytest.raises(WebToolError) as error:
            await client.search(WebSearchInput(query="API"))
        assert error.value.category == "response_too_large" and stream.closed

    for content, succeeds in (("x" * 1048576, True), ("中" * 349526, False)):
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"title": "", "content": content})), trust_env=False) as http:
            client = DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"}))
            if succeeds:
                assert (await client.fetch(WebFetchInput(url="https://example.com/"))).total_chars == 1048576
            else:
                with pytest.raises(WebToolError) as error:
                    await client.fetch(WebFetchInput(url="https://example.com/"))
                assert error.value.category == "response_too_large"


@pytest.mark.parametrize("parts,budget,expected_reads", [
    ([b'{"title":"","content":"', b"a" * 1048576, b"b", b'","unused":"never read"}'], 1048576, 3),
    ([b'{"title":"","con', b'tent":"\\u4e', b'2d\\u4e2d\\u4e2d', b'\\u4e2d', b'"}'], 10, 4),
    ([b'{"content":"', b'\\ud83e', b'\\udeb5', b'\\ud83e\\udeb5', b'\\ud83e\\udeb5', b'","title":""}'], 8, 5),
])
async def test_content_budget_stops_before_response_tail(parts, budget, expected_reads):
    stream = StreamingBody(parts)
    environment = replace(load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"}), web_content_max_bytes=budget)
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=stream)), trust_env=False) as http:
        with pytest.raises(WebToolError) as error:
            await DeepSeekWebClient(http, environment).fetch(WebFetchInput(url="https://example.com/"))
    assert (error.value.category, error.value.outcome) == ("response_too_large", "known")
    assert stream.closed and stream.read_count == expected_reads


async def test_nested_fetch_json_is_a_safe_error_and_closes_stream():
    body = b'{"unused":' + b"[" * 10000 + b"0" + b"]" * 10000 + b',"title":"","content":"page"}'
    stream = StreamingBody([body, b"unread tail"])
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, stream=stream)), trust_env=False) as http:
        client = DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"}))
        with pytest.raises(WebToolError) as error:
            await client.fetch(WebFetchInput(url="https://example.com/"))
    assert (error.value.category, error.value.outcome) == ("invalid_response", "known")
    assert str(error.value) == "invalid_response"
    assert stream.closed and stream.read_count == 1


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
