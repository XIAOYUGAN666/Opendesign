"""Opt-in billable Search/Fetch component acceptance, not Server/native proof."""
import os
from urllib.parse import urlsplit

import httpx
import pytest

from app.agent.params.tools.client import DeepSeekWebClient
from app.agent.params.tools.environment import load_tool_environment
from app.agent.params.tools.schemas import WebFetchInput, WebSearchInput

pytestmark = [pytest.mark.live_web_tools, pytest.mark.skipif(
    os.getenv("RUN_WEB_SEARCH_LIVE_TESTS") != "1",
    reason="Set RUN_WEB_SEARCH_LIVE_TESTS=1 with an existing official DeepSeek key; billable",
)]


@pytest.mark.parametrize("query", [
    "site:docs.langchain.com python tools API",
    "site:docs.langchain.com 工具 参数 Python",
])
async def test_live_official_document_sources(query):
    environment = load_tool_environment()
    if environment.deepseek_search_api_key is None:
        pytest.skip("DeepSeek search credential not configured; may reuse model key")
    async with httpx.AsyncClient(trust_env=False, follow_redirects=False) as http:
        result = await DeepSeekWebClient(http, environment).search(WebSearchInput(query=query))
    assert result.results
    assert any(urlsplit(row.url).hostname == "docs.langchain.com" for row in result.results)


async def test_live_markdown_body_preserves_document_reference():
    environment = load_tool_environment()
    if environment.deepseek_search_api_key is None:
        pytest.skip("DeepSeek search credential not configured; may reuse model key")
    async with httpx.AsyncClient(trust_env=False, follow_redirects=False) as http:
        client = DeepSeekWebClient(http, environment)
        url = "https://docs.langchain.com/oss/python/langchain/tools"
        result = await client.fetch(WebFetchInput(url=url))
        if result.next_start_char is not None:
            continuation = await client.fetch(WebFetchInput(
                url=url, start_char=result.next_start_char, max_chars=2000))
            assert continuation.start_char == result.next_start_char
            assert continuation.content and continuation.end_char > continuation.start_char
    assert result.title and result.content and result.content_sha256
    assert "tool" in result.content.lower()
    assert "```" in result.content
    assert "@tool" in result.content or "def " in result.content
    assert result.end_char <= 20000

# This module makes at most two Search and two Fetch requests per complete run,
# below the 20/20 plan cap; no retry/model loop or user Workspace is involved.
