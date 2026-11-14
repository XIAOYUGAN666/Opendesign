"""Project model-facing tool results without replacing the saved conversation."""

import asyncio
import hashlib
import json
from collections.abc import Callable, Sequence
from typing import Annotated, Any

from langchain.agents.middleware import AgentState, ExtendedModelResponse, ModelRequest, wrap_model_call
from langchain_core.messages import BaseMessage, ToolMessage
from langgraph.config import get_config
from langgraph.types import Command
from typing_extensions import NotRequired

from app.agent.params.middleware.context_tokens import (
    estimate_input_tokens,
    is_media_content_block,
    request_input_limit,
)
from app.agent.params.tools.result_read import result_path


def tool_batch_budget(limit: int, used: int) -> int:
    remaining = max(0, limit - used - max(1024, limit * 5 // 100))
    return min(20_000, limit // 10, remaining // 4)


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def _merge_projections(left: dict[str, str], right: dict[str, str]) -> dict[str, str]:
    return {**left, **right}


class ToolResultBudgetState(AgentState):
    tool_result_projections: NotRequired[Annotated[dict[str, str], _merge_projections]]


def _projection_key(message: ToolMessage) -> str:
    return message.id or message.tool_call_id


def _has_media(message: BaseMessage) -> bool:
    return isinstance(message.content, list) and any(
        is_media_content_block(block) for block in message.content
    )


def _snapshot(message: ToolMessage) -> dict:
    artifact = message.artifact
    if message.name in {"web_search", "web_fetch"} and isinstance(artifact, dict):
        result = artifact.get("result")
        if isinstance(result, dict):
            if result.get("operation") == "fetch" and isinstance(result.get("content"), str):
                return {
                    "content": result["content"],
                    "source": {"title": result.get("title", ""), "url": result.get("url", "")},
                }
            if result.get("operation") == "search" and isinstance(result.get("results"), list):
                return {"content": _json(result["results"])}
    return {"content": message.content if isinstance(message.content, str) else _json(message.content)}


def _excerpt(data: str, reference: str, start: int, allowance: int, count, source=None) -> str:
    if start > len(data):
        return "result_position_invalid"

    def render(end: int) -> str:
        return _json({
            "result_ref": reference,
            "position": start,
            "end_position": end,
            "total": len(data),
            "next_position": end if end < len(data) else None,
            "eof": end == len(data),
            "content": data[start:end],
            **({"source": source} if source else {}),
        })

    low, high = start, len(data)
    while low < high:
        mid = (low + high + 1) // 2
        if count(render(mid)) <= allowance:
            low = mid
        else:
            high = mid - 1
    return render(low)


async def project_tool_results(
    messages: Sequence[BaseMessage], budget: int, count: Callable[[str], int], backend,
    previous: dict[str, str] | None = None,
) -> list[BaseMessage]:
    previous = previous or {}
    eligible = [
        message for message in messages
        if isinstance(message, ToolMessage) and message.status != "error"
        and _projection_key(message) not in previous
        and not _has_media(message)
    ]
    remaining = budget
    pending = len(eligible)
    projected: list[BaseMessage] = []
    for message in messages:
        if not isinstance(message, ToolMessage) or message.status == "error" or _has_media(message):
            projected.append(message)
            continue
        if _projection_key(message) in previous:
            projected.append(message.model_copy(update={"content": previous[_projection_key(message)]}))
            continue
        share = remaining // pending
        pending -= 1
        if message.name == "read_tool_result" and isinstance(message.artifact, dict):
            ref = message.artifact["result_ref"]
            [result] = await backend.adownload_files([result_path(ref)])
            if result.content is None:
                content = "result_unavailable"
            else:
                snapshot = json.loads(result.content)
                content = _excerpt(snapshot["content"], ref, message.artifact["position"],
                                   share, count, snapshot.get("source"))
        else:
            rendered = message.content if isinstance(message.content, str) else _json(message.content)
            if count(rendered) <= share:
                remaining -= count(rendered)
                projected.append(message)
                continue
            data = _snapshot(message)
            snapshot = _json(data)
            ref = hashlib.sha256(f"{message.tool_call_id}\0{snapshot}".encode()).hexdigest()
            result = await backend.awrite(result_path(ref), snapshot)
            if result.error is not None:
                raise RuntimeError("tool_result_storage_failed")
            content = _excerpt(data["content"], ref, 0, share, count, data.get("source"))
        remaining = max(0, remaining - count(content))
        projected.append(message.model_copy(update={"content": content}))
    return projected


def create_tool_result_budget_middleware(backend):
    @wrap_model_call(state_schema=ToolResultBudgetState)
    async def project_results(request: ModelRequest, handler):
        compaction = request.state.get("_summarization_event") or {}
        cutoff = compaction.get("cutoff_index")
        summary = compaction.get("summary_message")
        if type(cutoff) is not int or not 0 <= cutoff <= len(request.messages) or not isinstance(summary, BaseMessage):
            cutoff = 0
            summary = None
        active_messages = request.messages[cutoff:]
        if not any(isinstance(message, ToolMessage) for message in active_messages):
            return await handler(request)
        model_id = get_config().get("metadata", {}).get("context.model", "")
        limit = request_input_limit(request, model_id)
        previous = request.state.get("tool_result_projections", {})
        base_messages = [
            message.model_copy(update={"content": previous.get(_projection_key(message), "")})
            if isinstance(message, ToolMessage) and message.status != "error"
            and not _has_media(message) else message
            for message in active_messages
        ]
        def count(content: str) -> int:
            sample = ToolMessage(content, tool_call_id="")
            return estimate_input_tokens(request.override(
                messages=[sample], tools=[], system_message=None, response_format=None,
            ))

        references = sum(
            isinstance(message, ToolMessage) and message.status != "error"
            and _projection_key(message) not in previous
            and not _has_media(message)
            for message in active_messages
        )
        used = (await asyncio.to_thread(
            estimate_input_tokens, request.override(messages=([summary] if summary is not None else []) + base_messages),
        ))
        envelope = _excerpt("", "0" * 64, 0, 0, len)
        used += references * (await asyncio.to_thread(count, envelope) + 24)
        budget = tool_batch_budget(limit, used) if limit is not None else 0
        messages = await project_tool_results(active_messages, budget, count, backend, previous)
        response = await handler(request.override(messages=[*request.messages[:cutoff], *messages]))
        projections = {
            _projection_key(projected): projected.content
            for original, projected in zip(active_messages, messages, strict=True)
            if isinstance(projected, ToolMessage)
            and isinstance(projected.content, str)
            and projected.content != original.content
            and _projection_key(projected) not in previous
        }
        if not projections:
            return response
        return ExtendedModelResponse(
            model_response=response, command=Command(update={"tool_result_projections": projections}),
        )

    return project_results
