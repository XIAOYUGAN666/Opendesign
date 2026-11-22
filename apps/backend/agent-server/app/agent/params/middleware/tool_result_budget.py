"""Apply Codex-style text output limits at the model request boundary."""

from collections.abc import Sequence

from langchain.agents.middleware import wrap_model_call
from langchain_core.messages import BaseMessage, ToolMessage

from app.agent.params.subagents.knowledge_researcher.dependencies import knowledge_tasks

_TOOL_OUTPUT_TOKENS = 10_000
_APPROX_BYTES_PER_TOKEN = 4


def _truncate_text(text: str, max_tokens: int) -> str:
    # OpenAI Codex's token truncation splits a UTF-8 byte budget across both ends.
    data = text.encode("utf-8")
    budget = max_tokens * _APPROX_BYTES_PER_TOKEN
    if len(data) <= budget:
        return text
    left = budget // 2
    right = budget - left
    prefix = data[:left].decode("utf-8", errors="ignore")
    suffix = data[len(data) - right :].decode("utf-8", errors="ignore")
    omitted = (len(data) - budget + _APPROX_BYTES_PER_TOKEN - 1) // _APPROX_BYTES_PER_TOKEN
    return f"{prefix}\n…{omitted} tokens truncated…\n{suffix}"


def project_tool_results(
    messages: Sequence[BaseMessage], *, max_tokens: int = _TOOL_OUTPUT_TOKENS
) -> list[BaseMessage]:
    structured_tasks = knowledge_tasks(messages)
    projected: list[BaseMessage] = []
    for message in messages:
        if (
            not isinstance(message, ToolMessage)
            or message.status == "error"
            or message.tool_call_id in structured_tasks
        ):
            projected.append(message)
            continue
        content = message.content
        if isinstance(content, str):
            trimmed = _truncate_text(content, max_tokens)
            if trimmed != content:
                message = message.model_copy(update={"content": trimmed})
        elif all(
            isinstance(block, str)
            or (block.get("type") == "text" and isinstance(block.get("text"), str))
            for block in content
        ):
            text = "\n".join(block if isinstance(block, str) else block["text"] for block in content)
            trimmed = _truncate_text(text, max_tokens)
            if trimmed != text:
                message = message.model_copy(update={"content": [{"type": "text", "text": trimmed}]})
        projected.append(message)
    return projected


@wrap_model_call
async def limit_tool_output(request, handler):
    return await handler(request.override(messages=project_tool_results(request.messages)))
