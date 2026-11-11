"""Project model-facing tool results without replacing the saved conversation."""

import hashlib
import json
from collections.abc import Callable, Sequence
from typing import Any

from langchain.agents.middleware import ModelRequest, wrap_model_call
from langchain_core.messages import BaseMessage, ToolMessage
from langgraph.config import get_config

from app.agent.params.middleware.context_tokens import estimate_context, request_input_limit
from app.agent.params.tools.result_read import result_path


def tool_batch_budget(limit: int, used: int) -> int:
    remaining = max(0, limit - used - max(1024, limit * 5 // 100))
    return min(20_000, limit // 10, remaining // 4)


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def _snapshot(message: ToolMessage) -> str | list:
    artifact = message.artifact
    if message.name in {"web_search", "web_fetch"} and isinstance(artifact, dict):
        result = artifact.get("result")
        if isinstance(result, dict):
            if result.get("operation") == "fetch" and isinstance(result.get("content"), str):
                return result["content"]
            if result.get("operation") == "search" and isinstance(result.get("results"), list):
                return result["results"]
    return message.content if isinstance(message.content, str) else _json(message.content)


def _excerpt(data: str | list, reference: str, start: int, allowance: int, count) -> str:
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
    messages: Sequence[BaseMessage], budget: int, count: Callable[[str], int], backend
) -> list[BaseMessage]:
    eligible = [
        message for message in messages
        if isinstance(message, ToolMessage) and message.status != "error"
    ]
    remaining = budget
    pending = len(eligible)
    projected: list[BaseMessage] = []
    for message in messages:
        if not isinstance(message, ToolMessage) or message.status == "error":
            projected.append(message)
            continue
        share = remaining // pending
        pending -= 1
        if message.name == "read_tool_result" and isinstance(message.artifact, dict):
            ref = message.artifact["result_ref"]
            [result] = await backend.adownload_files([result_path(ref)])
            content = (
                _excerpt(json.loads(result.content), ref, message.artifact["position"], share, count)
                if result.content is not None else "result_unavailable"
            )
        else:
            rendered = message.content if isinstance(message.content, str) else _json(message.content)
            if count(rendered) <= share:
                remaining -= count(rendered)
                projected.append(message)
                continue
            data = _snapshot(message)
            if isinstance(data, list) and any(count(_json(item)) > share // 2 for item in data):
                # A single long structured row must remain readable even when
                # it cannot fit in a request as a whole.
                data = _json(data)
            snapshot = _json(data)
            ref = hashlib.sha256(f"{message.tool_call_id}\0{snapshot}".encode()).hexdigest()
            result = await backend.awrite(result_path(ref), snapshot)
            if result.error is not None:
                raise RuntimeError("tool_result_storage_failed")
            content = _excerpt(data, ref, 0, share, count)
        remaining = max(0, remaining - count(content))
        projected.append(message.model_copy(update={"content": content}))
    return projected


def create_tool_result_budget_middleware(backend):
    @wrap_model_call
    async def project_results(request: ModelRequest, handler):
        if not any(isinstance(message, ToolMessage) for message in request.messages):
            return await handler(request)
        model_id = get_config().get("metadata", {}).get("context.model", "")
        limit = request_input_limit(request, model_id)
        base_messages = [
            message.model_copy(update={"content": ""})
            if isinstance(message, ToolMessage) and message.status != "error" else message
            for message in request.messages
        ]
        def count(content: str) -> int:
            sample = ToolMessage(content, tool_call_id="")
            return estimate_context(request.override(
                messages=[sample], tools=[], system_message=None, response_format=None,
            )).tools

        envelope = _excerpt("", "0" * 64, 0, 0, count)
        references = sum(
            isinstance(message, ToolMessage) and message.status != "error"
            for message in request.messages
        )
        used = estimate_context(request.override(messages=base_messages)).total
        used += references * (count(envelope) + 24)
        budget = tool_batch_budget(limit, used) if limit is not None else 0
        messages = await project_tool_results(request.messages, budget, count, backend)
        return await handler(request.override(messages=messages))

    return project_results
