"""Official asynchronous web tools guarded by the approval dispatch gate."""
from __future__ import annotations

import json
from typing import Annotated

from langchain_core.tools import InjectedToolCallId, tool

from app.agent.params.middleware.approval.web_dispatch import consume_web_dispatch, guard_web_dispatch_tool
from app.agent.params.tools.client import WebToolError, borrow_web_client
from app.agent.params.tools.schemas import (
    WebFetchInput, WebFetchResult, WebReadArtifactV1, WebSearchInput, WebSearchResult,
)
from app.agent.tool_error import tool_error_artifact, tool_error_message


def render_web_result(result: WebSearchResult | WebFetchResult) -> tuple[str, dict[str, object]]:
    artifact = WebReadArtifactV1(result=result).model_dump(mode="json")
    if isinstance(result, WebSearchResult):
        return json.dumps(artifact["result"], ensure_ascii=False, separators=(",", ":")), artifact
    title = " ".join(result.title.split())[:500]
    return f"### {title}\n{result.url}\n\n{result.content}\n\nCharacters {result.start_char}–{result.end_char} of {result.total_chars}.", artifact


def _web_failure(error: WebToolError, name: str, tool_call_id: str):
    if error.outcome == "unknown":
        raise error
    outcome = "not_dispatched" if error.outcome == "not_dispatched" else "failed"
    message = tool_error_message(
        {"id": tool_call_id, "name": name},
        error.category,
        tool_error_artifact("web", outcome, error.details),
    )
    return message, None


@tool("web_search", args_schema=WebSearchInput, response_format="content_and_artifact")
async def _search(query: str, tool_call_id: Annotated[str, InjectedToolCallId], count: int = 8,
                  ori_question: str | None = None, localization: str | None = None):
    """Search through DeepSeek without page bodies. Use web_fetch for the body.

    Use necessary keywords, site: to prefer official docs, site:a OR site:b
    to combine sites, -site: to exclude a site, -word or -"phrase" to exclude
    content, "exact phrase" to match API names, lang:zh,en for languages, and
    after:/before: for dates. Combine operators as needed. Use summary and
    date to select evidence; rerank_score >= 1.5 and authority >= 3 are hints.
    If empty, relax date, language, site or exact matching constraints.
    """
    request = WebSearchInput(query=query, count=count, ori_question=ori_question, localization=localization)
    consume_web_dispatch("web_search", request.model_dump(exclude_none=True))
    try:
        async with borrow_web_client() as client:
            return render_web_result(await client.search(request))
    except WebToolError as error:
        return _web_failure(error, "web_search", tool_call_id)


@tool("web_fetch", args_schema=WebFetchInput, response_format="content_and_artifact")
async def _fetch(url: str, tool_call_id: Annotated[str, InjectedToolCallId]):
    """Fetch the body of a public page. Use read_tool_result with next_position
    until EOF to continue the same saved page. Fetch again only to get a new snapshot.
    """
    consume_web_dispatch("web_fetch", {"url": url})
    try:
        async with borrow_web_client() as client:
            return render_web_result(await client.fetch(WebFetchInput(url=url)))
    except WebToolError as error:
        return _web_failure(error, "web_fetch", tool_call_id)


_search.handle_tool_error = True
_fetch.handle_tool_error = True
web_search = guard_web_dispatch_tool(_search)
web_fetch = guard_web_dispatch_tool(_fetch)
