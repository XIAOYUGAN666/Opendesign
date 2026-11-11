"""Estimate disjoint categories from a model request, never from stored history."""

import asyncio
import json
from dataclasses import dataclass

from langchain.agents.middleware import AgentMiddleware, AgentState, ExtendedModelResponse, ModelRequest
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableBinding
from langchain_core.utils.function_calling import convert_to_openai_tool
from langgraph.config import get_config
from langgraph.errors import GraphInterrupt
from langgraph.graph.ui import push_ui_message
from langgraph.types import Command
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel
from typing_extensions import NotRequired

from app.agent.params.model.catalog import MODEL_CAPACITIES, resolve_input_limit

COMPACTION_THRESHOLD = 85
_unavailable_tokenizers: set[str] = set()


def compaction_trigger(limit: int | None) -> int | None:
    return (limit * COMPACTION_THRESHOLD + 99) // 100 if limit is not None else None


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
    encoding_key = getattr(model, "model_name", None)
    if isinstance(model, BaseChatModel) and not type(model).__module__.startswith("langchain_openai"):
        # The inherited tokenizer is GPT-2, not the active provider's tokenizer.
        counter = None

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
        if callable(counter) and encoding_key not in _unavailable_tokenizers:
            try:
                return counter(data)
            except (ImportError, KeyError, NotImplementedError, ValueError, OSError):
                if isinstance(encoding_key, str):
                    _unavailable_tokenizers.add(encoding_key)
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


class ContextTokenBreakdown(BaseModel):
    system: int
    messages: int
    tools: int
    other: int


class ContextUsageRecord(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
    thread_id: str
    run_id: str
    branch_checkpoint_id: str | None = None
    request_sequence: int
    model_id: str
    context_window: int | None = None
    effective_input_limit: int | None
    compaction_threshold_percent: int = COMPACTION_THRESHOLD
    estimated: ContextTokenBreakdown
    reported_input_tokens: int | None = None


class ContextCompactionRecord(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
    thread_id: str
    run_id: str
    request_sequence: int
    summary: str | None
    failed: bool = False


class ContextUsageState(AgentState):
    context_usage: NotRequired[dict]


def _summary_message(messages):
    return next(
        (message for message in messages if message.additional_kwargs.get("lc_source") == "summarization"),
        None,
    )


def _summary_text(content: str) -> str:
    start = content.find("<summary>\n")
    end = content.rfind("\n</summary>")
    if 0 <= start < end:
        return content[start + len("<summary>\n"):end]
    prefix = "Here is a summary of the conversation to date:\n\n"
    return content.removeprefix(prefix)


class ContextUsageMiddleware(AgentMiddleware):
    state_schema = ContextUsageState

    def __init__(self, effective):
        self.effective = effective

    async def awrap_model_call(self, request: ModelRequest, handler):
        if self.effective is None:
            return await handler(request)
        config = get_config()
        configurable = config.get("configurable", {})
        info = getattr(request.runtime, "execution_info", None)
        thread_id = str(configurable.get("thread_id", ""))
        if thread_id != str(self.effective.thread_id) or (info and "|" in info.checkpoint_ns):
            return await handler(request)
        model_id = config.get("metadata", {}).get("context.model", "")
        previous = request.state.get("context_usage", {})
        sequence = previous.get("requestSequence", 0) + 1
        estimate = await asyncio.to_thread(estimate_context, request)
        run_id = str(self.effective.logical_run_id)
        capacity = MODEL_CAPACITIES.get(model_id)
        usage = ContextUsageRecord(
            thread_id=thread_id, run_id=run_id,
            branch_checkpoint_id=getattr(info, "checkpoint_id", None),
            request_sequence=sequence, model_id=model_id,
            context_window=capacity.context_window if capacity else None,
            effective_input_limit=request_input_limit(request, model_id),
            estimated=ContextTokenBreakdown(
                system=estimate.system, messages=estimate.messages,
                tools=estimate.tools, other=estimate.other,
            ),
        )
        summary = _summary_message(request.messages)
        prior_summary = (request.state.get("_summarization_event") or {}).get("summary_message")
        if summary == prior_summary:
            summary = None

        event_id = f"context:{thread_id}:{run_id}:{sequence}"
        push_ui_message("context_usage", usage.model_dump(by_alias=True), id=event_id, state_key=None)

        def publish_compaction(*, failed: bool):
            if summary is None or not isinstance(summary.content, str):
                return
            record = ContextCompactionRecord(
                thread_id=thread_id, run_id=run_id, request_sequence=sequence,
                summary=_summary_text(summary.content), failed=failed,
            )
            push_ui_message("context_compaction", record.model_dump(by_alias=True),
                            id=f"compact:{thread_id}:{run_id}:{sequence}")

        try:
            response = await handler(request)
        except GraphInterrupt:
            raise
        except Exception:
            publish_compaction(failed=True)
            raise
        publish_compaction(failed=False)
        actual = next((
            item.usage_metadata.get("input_tokens")
            for item in reversed(response.result)
            if isinstance(item, AIMessage) and item.usage_metadata is not None
        ), None)
        final = usage.model_copy(update={"reported_input_tokens": actual}).model_dump(by_alias=True)
        push_ui_message("context_usage", final, id=event_id, state_key=None)
        return ExtendedModelResponse(model_response=response, command=Command(update={"context_usage": final}))
