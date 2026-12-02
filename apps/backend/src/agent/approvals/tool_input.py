"""Resolve explicit user text references before MCP admission."""

import json
import re
from collections.abc import Sequence
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage

from src.agent.plugins.errors import PluginAdmissionError
from src.agent.subagents.collaboration.tasks import latest_user_reference

_NAME = r"[A-Za-z][A-Za-z0-9_-]{0,63}"
_REFERENCE = re.compile(r"\{\{tool-input:(" + _NAME + r")\}\}")
_LABEL = re.compile(r"(?:[^\s`]+[ \t]+)?tool-input:(" + _NAME + r")[ \t]*")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})([^\r\n]*)\r?\n", re.MULTILINE)
_MAX_INPUT_BYTES = 256 * 1024


def _named_inputs(source: str, requested: set[str]) -> dict[str, str]:
    inputs: dict[str, str] = {}
    offset = 0
    while opening := _FENCE.search(source, offset):
        fence, info = opening.groups()
        label = _LABEL.fullmatch(info.strip())
        closing = re.compile(
            r"^ {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}[ \t]*\r?$",
            re.MULTILINE,
        ).search(source, opening.end())
        if closing is None:
            break
        offset = closing.end()
        if label is None or (name := label[1]) not in requested:
            continue
        value = source[opening.end():closing.start()]
        if name in inputs or len(value.encode("utf-8")) > _MAX_INPUT_BYTES:
            raise PluginAdmissionError("ACTION_ARGUMENTS_INVALID")
        inputs[name] = value
    if inputs.keys() != requested:
        raise PluginAdmissionError("ACTION_ARGUMENTS_INVALID")
    return inputs


def materialize_tool_input(
    tool_call: dict[str, Any], ai_message: AIMessage, messages: Sequence[BaseMessage],
) -> None:
    args = tool_call.get("args")
    if not isinstance(args, dict):
        return
    references = {
        field: match[1]
        for field, value in args.items()
        if isinstance(value, str) and (match := _REFERENCE.fullmatch(value))
    }
    if not references:
        return
    source = latest_user_reference(messages, include_forwarded=True)
    values = _named_inputs(source or "", set(references.values()))
    if sum(len(values[name].encode("utf-8")) for name in references.values()) > _MAX_INPUT_BYTES:
        raise PluginAdmissionError("ACTION_ARGUMENTS_INVALID")
    args.update({field: values[name] for field, name in references.items()})

    # Responses API replay uses function-call content when present.
    if isinstance(ai_message.content, list):
        for block in ai_message.content:
            if (
                isinstance(block, dict)
                and block.get("type") == "function_call"
                and block.get("call_id") == tool_call["id"]
            ):
                block["arguments"] = json.dumps(args, ensure_ascii=False)
