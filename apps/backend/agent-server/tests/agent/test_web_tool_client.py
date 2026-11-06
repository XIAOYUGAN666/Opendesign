import hashlib
import json

import httpx
import pytest

from app.agent.params.tools.client import DeepSeekWebClient, WebToolError
from app.agent.params.tools.environment import load_tool_environment
from app.agent.params.tools.schemas import WebFetchInput, WebReadArtifactV1, WebSearchInput


def search_item(**changes):
    return {"title": "文档", "url": "https://docs.langchain.com/", "snippet": "短摘要",
            "summary": "中文🪵" * 700, "date": None, "rerank_score": 2.4,
            "content": "", "site_name": None, "site_icon": None, "authority": 3, **changes}


async def test_fixed_origin_and_payload():
    requests = []

    def handler(request):
        requests.append(request)
        assert request.method == "POST"
        assert request.headers["authorization"] == "Bearer synthetic-official-key"
        assert request.headers["content-type"] == "application/json"
        assert "cookie" not in request.headers
        assert request.extensions["timeout"]["connect"] == 5.0
        return httpx.Response(200, json={"results": [search_item(), search_item(url="http://localhost/")]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False,
                               params={"unwanted": "value"}, headers={"Cookie": "private=value"}) as http:
        client = DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic-official-key"}))
        result = await client.search(WebSearchInput(query="中文 API"))
        assert not http.is_closed
    assert str(requests[0].url) == "https://api.deepseek.com/v1/tools/search"
    assert json.loads(requests[0].content) == {"query": "中文 API", "count": 5, "need_content": False}
    assert result.operation == "search"
    assert result.query == "中文 API"
    assert len(result.results) == 1
    assert result.results[0].published_at is None
    assert result.results[0].snippet == ("中文🪵" * 700)[:1500]
    assert result.fetched_at.utcoffset().total_seconds() == 0


async def test_fetch_slice_and_eof():
    content = "# 文档\n\n```python\nx = '🪵中'\n```\n[link](https://example.com/)\n"
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"title": "文档", "content": content, "unused": "ignored"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False) as http:
        client = DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"}))
        first = await client.fetch(WebFetchInput(url="https://docs.langchain.com/", max_chars=25))
        rest = await client.fetch(WebFetchInput(url=first.url, start_char=first.next_start_char))
        eof = await client.fetch(WebFetchInput(url=first.url, start_char=10000))
    assert first.content == content[:25]
    assert first.content + rest.content == content
    assert first.total_chars == len(content)
    assert first.end_char == first.next_start_char == 25
    assert rest.next_start_char is None
    assert first.content_sha256 == hashlib.sha256(content.encode()).hexdigest() == rest.content_sha256
    assert eof.content == "" and eof.next_start_char is None
    assert eof.start_char == eof.end_char == len(content)
    assert all(str(r.url) == "https://api.deepseek.com/v1/tools/fetch" for r in requests)
    assert all(json.loads(r.content) == {"url": first.url} for r in requests)
    assert "raw_body" not in WebReadArtifactV1(result=first).model_dump_json()


async def test_existing_deepseek_key_can_be_reused(monkeypatch):
    from app.agent.params.model.environment import load_model_environment

    shared = "synthetic-reusable-official-key"
    # Both existing server-side owners may read the same synthetic value.
    monkeypatch.setenv("DEEPSEEK_API_KEY", shared)
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-other-provider-key")
    model = load_model_environment()
    environment = load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": shared})
    assert environment.deepseek_search_api_key.get_secret_value() == shared
    assert model.deepseek_api_key == shared
    assert shared not in repr(environment)
    calls = []

    def handler(request):
        assert request.headers["authorization"] == "Bearer " + shared
        calls.append(request.url.path)
        return httpx.Response(200, json={"results": []} if request.url.path.endswith("search") else
                              {"title": "", "content": "正文"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False) as http:
        client = DeepSeekWebClient(http, environment)
        assert (await client.search(WebSearchInput(query="API"))).results == []
        assert (await client.fetch(WebFetchInput(url="https://docs.langchain.com/"))).content == "正文"
    assert calls == ["/v1/tools/search", "/v1/tools/fetch"]


async def test_missing_configuration_never_dispatches_or_uses_old_key():
    def handler(request):
        pytest.fail("unconfigured tools must not dispatch")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False) as http:
        client = DeepSeekWebClient(http, load_tool_environment({"TAVILY_API_KEY": "synthetic-old-key"}))
        for request in (WebSearchInput(query="API"), WebFetchInput(url="https://example.com/")):
            with pytest.raises(WebToolError) as error:
                await (client.search(request) if isinstance(request, WebSearchInput) else client.fetch(request))
            assert (error.value.category, error.value.outcome) == ("not_configured", "not_dispatched")


@pytest.mark.parametrize("status,category", [
    (400, "invalid_parameters"), (401, "authentication_failed"), (402, "insufficient_balance"),
    (403, "authentication_failed"), (404, "extraction_failed"), (408, "timeout"),
    (413, "response_too_large"), (429, "rate_limited"), (500, "upstream_unavailable"),
    (502, "upstream_unavailable"), (503, "upstream_unavailable"), (302, "upstream_unavailable"),
])
async def test_http_errors_are_safe_known_and_never_retried(status, category):
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(status, text="sensitive upstream body", headers={"Location": "http://localhost/"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False, follow_redirects=True) as http:
        client = DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"}))
        with pytest.raises(WebToolError) as error:
            await client.fetch(WebFetchInput(url="https://example.com/"))
    assert (error.value.category, error.value.outcome) == (category, "known")
    assert str(error.value) == category
    assert calls == 1


@pytest.mark.parametrize("body", [b"not json secret", b"[]", b'{"results":null}',
    b'{"results":[{"title":7,"url":"https://example.com/","summary":"a","date":null}]}',
    b'{"results":[{"title":"x","url":"https://example.com/","summary":7,"date":null}]}',
    b'{"results":[{"title":"x","url":"https://example.com/","summary":"a","date":"bad"}]}'])
async def test_invalid_search_response(body):
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=body)), trust_env=False) as http:
        client = DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"}))
        with pytest.raises(WebToolError) as error:
            await client.search(WebSearchInput(query="API"))
    assert (error.value.category, error.value.outcome) == ("invalid_response", "known")
    assert str(error.value) == "invalid_response"


@pytest.mark.parametrize("payload,category", [({}, "invalid_response"), ({"title": "x", "content": 7}, "invalid_response"),
    ({"title": "x", "content": ""}, "extraction_failed")])
async def test_invalid_fetch_response(payload, category):
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload)), trust_env=False) as http:
        client = DeepSeekWebClient(http, load_tool_environment({"DEEPSEEK_SEARCH_API_KEY": "synthetic"}))
        with pytest.raises(WebToolError) as error:
            await client.fetch(WebFetchInput(url="https://example.com/"))
    assert (error.value.category, error.value.outcome) == (category, "known")
