"""Official asynchronous web tools guarded by the approval dispatch gate."""
from __future__ import annotations

from typing import Annotated

from langchain_core.tools import InjectedToolCallId, ToolException, tool

from app.agent.params.middleware.approval.web_dispatch import consume_web_dispatch, guard_web_dispatch_tool
from app.agent.params.tools.client import WebToolError, borrow_web_client
from app.agent.params.tools.schemas import (
    WebFetchInput, WebFetchResult, WebReadArtifactV1, WebSearchInput, WebSearchResult,
)


def render_web_result(result: WebSearchResult | WebFetchResult) -> tuple[str, dict[str, object]]:
    artifact = WebReadArtifactV1(result=result).model_dump(mode="json")
    if isinstance(result, WebSearchResult):
        lines = [f"Search results for: {result.query}"]
        for item in result.results:
            title = " ".join(item.title.split())[:500]
            lines.extend([f"\n### {title}", item.url, item.snippet])
        return "\n".join(lines), artifact
    title = " ".join(result.title.split())[:500]
    return f"### {title}\n{result.url}\n\n{result.content}\n\nCharacters {result.start_char}–{result.end_char} of {result.total_chars}.", artifact


def _raise_known(error: WebToolError) -> None:
    if error.outcome == "unknown":
        raise error
    raise ToolException(error.category) from None


@tool("web_search", args_schema=WebSearchInput, response_format="content_and_artifact")
async def _search(query: str, tool_call_id: Annotated[str, InjectedToolCallId], count: int = 5):
    """Search the public web through DeepSeek using necessary technical keywords."""
    consume_web_dispatch("web_search", {"query": query, "count": count})
    try:
        async with borrow_web_client() as client:
            return render_web_result(await client.search(WebSearchInput(query=query, count=count)))
    except WebToolError as error:
        _raise_known(error)


@tool("web_fetch", args_schema=WebFetchInput, response_format="content_and_artifact")
async def _fetch(url: str, tool_call_id: Annotated[str, InjectedToolCallId], start_char: int = 0, max_chars: int = 20000):
    """Read a bounded character range of a public web page through DeepSeek."""
    consume_web_dispatch("web_fetch", {"url": url, "start_char": start_char, "max_chars": max_chars})
    try:
        async with borrow_web_client() as client:
            return render_web_result(await client.fetch(WebFetchInput(url=url, start_char=start_char, max_chars=max_chars)))
    except WebToolError as error:
        _raise_known(error)


_search.handle_tool_error = True
_fetch.handle_tool_error = True
web_search = guard_web_dispatch_tool(_search)
web_fetch = guard_web_dispatch_tool(_fetch)
