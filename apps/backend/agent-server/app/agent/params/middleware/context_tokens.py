"""Estimate disjoint categories from a model request, never from stored history."""

import json
from dataclasses import dataclass

from langchain.agents.middleware import ModelRequest
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableBinding
from langchain_core.utils.function_calling import convert_to_openai_tool

from app.agent.params.model.catalog import resolve_input_limit


@dataclass(frozen=True)
class ContextEstimate:
    system: int
    messages: int
    tools: int
    other: int

    @property
    def total(self) -> int:
        return self.system + self.messages + self.tools + self.other


def _model_settings(request: ModelRequest):
    model = request.model
    settings = dict(request.model_settings)
    while isinstance(model, RunnableBinding):
        settings = {**model.kwargs, **settings}
        model = model.bound
    return model, settings


def request_input_limit(request: ModelRequest, model_id: str) -> int | None:
    model, settings = _model_settings(request)
    reserve = next(
        (
            value
            for name in ("max_output_tokens", "max_completion_tokens", "max_tokens")
            if type(value := settings.get(name, getattr(model, name, None))) is int
            and value > 0
        ),
        None,
    )
    limit = resolve_input_limit(model_id, reserve)
    if limit is not None:
        return limit
    profile = getattr(model, "profile", None) or {}
    value = profile.get("max_input_tokens")
    return value if type(value) is int and value > 0 else None


def estimate_context(request: ModelRequest) -> ContextEstimate:
    model = request.model
    while isinstance(model, RunnableBinding):
        model = model.bound
    counter = getattr(model, "get_num_tokens", None)

    def count(value) -> int:
        if value is None or value == "" or value == []:
            return 0
        if isinstance(value, list):
            return sum(
                1024 if isinstance(block, dict) and block.get("type") in {
                    "image", "image_url", "input_image", "audio", "video", "file"
                } else count(block)
                for block in value
            )
        data = value if isinstance(value, str) else json.dumps(
            value, ensure_ascii=False, default=str, separators=(",", ":")
        )
        if callable(counter):
            try:
                return counter(data)
            except (ImportError, KeyError, NotImplementedError, ValueError):
                pass
        # Conservative UTF-8 estimate when no applicable tokenizer is available.
        return len(data.encode("utf-8"))

    system = count(request.system_message.content) if request.system_message is not None else 0
    messages = tools = 0
    other = 3 * (len(request.messages) + int(request.system_message is not None))
    for message in request.messages:
        if message is request.system_message:
            continue
        if isinstance(message, SystemMessage) and message.additional_kwargs.get("lc_source") != "summarization":
            system += count(message.content)
        elif isinstance(message, ToolMessage):
            tools += count(message.content) + count(message.tool_call_id)
        else:
            content = message.content
            if isinstance(message, AIMessage):
                # Native content blocks and tool_calls can represent the same call.
                if isinstance(content, list):
                    tool_blocks = [
                        block for block in content
                        if isinstance(block, dict) and block.get("type") in {"tool_use", "tool_call", "function_call"}
                    ]
                    content = [block for block in content if block not in tool_blocks]
                else:
                    tool_blocks = []
                tools += count(message.tool_calls or tool_blocks)
            messages += count(content)
    for tool in request.tools:
        try:
            schema = convert_to_openai_tool(tool)
        except (TypeError, ValueError):
            schema = tool
        tools += count(schema)
    response_format = getattr(request, "response_format", None)
    if response_format is not None:
        schema_spec = getattr(response_format, "schema_spec", None)
        if schema_spec is not None:
            value = getattr(schema_spec, "json_schema", None)
            if type(response_format).__name__ == "ToolStrategy":
                tools += count([spec.json_schema for spec in response_format.schema_specs])
            else:
                other += count(value)
        elif type(response_format).__name__ == "ToolStrategy":
            tools += count([spec.json_schema for spec in response_format.schema_specs])
    return ContextEstimate(system, messages, tools, other)
