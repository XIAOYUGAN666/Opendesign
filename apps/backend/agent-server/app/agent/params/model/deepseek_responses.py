"""DeepSeek Responses via the official SDK and LangChain chat-model interface.

DeepSeek exposes plaintext reasoning events rather than OpenAI summary events.
Emit standard LangChain content blocks directly for streaming and checkpoints.
"""

from __future__ import annotations

import json
import re
from typing import Any, Literal

import openai
from langchain_core.language_models.chat_models import (
    BaseChatModel,
    agenerate_from_stream,
    generate_from_stream,
)
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from langchain_core.outputs import ChatGenerationChunk
from langchain_core.utils.function_calling import convert_to_openai_tool
from openai.types.responses import ResponseStreamEvent
from pydantic import Field, SecretStr, model_validator

from app.agent.params.model.environment import MissingModelEnvironmentError


def _input_content(content: str | list) -> str | list[dict]:
    if isinstance(content, str):
        return content
    parts = []
    for block in content:
        if isinstance(block, str):
            parts.append({"type": "input_text", "text": block})
        elif block.get("type") in {"text", "input_text"}:
            parts.append({"type": "input_text", "text": block["text"]})
        elif block.get("type") in {"image", "image_url", "input_image"}:
            url = block.get("url") or block.get("image_url")
            if isinstance(url, dict):
                url = url["url"]
            if not url:
                data = block.get("base64") or block.get("data")
                mime = block.get("mime_type") or block.get("mimeType")
                if not data or not mime:
                    raise ValueError(
                        "DeepSeek image input requires an image URL or typed base64 data"
                    )
                url = f"data:{mime};base64,{data}"
            parts.append({"type": "input_image", "image_url": url})
        else:
            raise ValueError("Unsupported DeepSeek Responses input content type")
    return parts


def _input_items(messages) -> list[dict]:
    items = []
    for message in messages:
        if isinstance(message, ToolMessage):
            items.append(
                {
                    "type": "function_call_output",
                    "call_id": message.tool_call_id,
                    "output": _input_content(message.content),
                }
            )
        elif isinstance(message, AIMessage):
            content = (
                message.content
                if isinstance(message.content, list)
                else [message.content]
            )
            for block in content:
                if isinstance(block, dict) and block.get("type") == "reasoning":
                    text = block.get("reasoning", "")
                    if text:
                        item = {
                            "type": "reasoning",
                            "summary": [],
                            "content": [{"type": "reasoning_text", "text": text}],
                        }
                        if block.get("id"):
                            item["id"] = block["id"]
                        items.append(item)
                else:
                    text = block if isinstance(block, str) else block.get("text", "")
                    if text:
                        items.append(
                            {"type": "message", "role": "assistant", "content": text}
                        )
            for call in message.tool_calls:
                items.append(
                    {
                        "type": "function_call",
                        "call_id": call["id"],
                        "name": call["name"],
                        "arguments": json.dumps(call["args"], ensure_ascii=False),
                    }
                )
        else:
            role = {"human": "user", "system": "system"}.get(
                message.type, getattr(message, "role", None)
            )
            if role not in {"user", "system", "developer"}:
                raise ValueError("Unsupported DeepSeek Responses message role")
            items.append(
                {
                    "type": "message",
                    "role": role,
                    "content": _input_content(message.content),
                }
            )
    return items


class _ResponseEvents:
    """One invocation's typed SDK events -> ordered LangChain chunks."""

    def __init__(self, model: str):
        self.model = model
        self.response_id = None
        self.terminal = False

    def convert(self, event: ResponseStreamEvent) -> ChatGenerationChunk | None:
        kind = event.type
        content: list[dict] = []
        tool_chunks = []
        metadata: dict[str, Any] = {
            "model_provider": "deepseek",
            "model_name": self.model,
        }
        usage = None
        if kind == "response.created":
            self.response_id = event.response.id
            return None
        if kind == "response.output_item.added":
            item = event.item
            if item.type == "reasoning":
                content = [
                    {
                        "type": "reasoning",
                        "reasoning": "",
                        "id": item.id,
                        "index": event.output_index,
                    }
                ]
            elif item.type == "function_call":
                tool_chunks = [
                    {
                        "name": item.name,
                        "id": item.call_id,
                        "args": "",
                        "index": event.output_index,
                    }
                ]
            else:
                return None
        elif kind == "response.reasoning_text.delta":
            content = [
                {
                    "type": "reasoning",
                    "reasoning": event.delta,
                    "index": event.output_index,
                }
            ]
        elif kind == "response.output_text.delta":
            content = [
                {"type": "text", "text": event.delta, "index": event.output_index}
            ]
        elif kind == "response.function_call_arguments.delta":
            tool_chunks = [
                {
                    "name": None,
                    "id": None,
                    "args": event.delta,
                    "index": event.output_index,
                }
            ]
        elif kind in {"response.completed", "response.incomplete"}:
            response = event.response
            self.terminal = True
            metadata.update(id=response.id, status=response.status)
            if response.incomplete_details:
                metadata["incomplete_details"] = (
                    response.incomplete_details.model_dump()
                )
            if response.usage:
                u = response.usage
                usage = {
                    "input_tokens": u.input_tokens,
                    "output_tokens": u.output_tokens,
                    "total_tokens": u.total_tokens,
                    "input_token_details": {
                        "cache_read": u.input_tokens_details.cached_tokens
                    },
                    "output_token_details": {
                        "reasoning": u.output_tokens_details.reasoning_tokens
                    },
                }
        elif kind in {"response.failed", "error"}:
            error = event.response.error if kind == "response.failed" else event
            code = getattr(error, "code", None)
            safe_code = (
                code
                if isinstance(code, str)
                and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", code)
                else "provider_error"
            )
            raise ValueError(f"DeepSeek Responses request failed: {safe_code}")
        else:
            return None
        return ChatGenerationChunk(
            message=AIMessageChunk(
                id=self.response_id,
                content=content,
                tool_call_chunks=tool_chunks,
                response_metadata=metadata,
                usage_metadata=usage,
                chunk_position="last" if self.terminal else None,
            )
        )


class DeepSeekResponses(BaseChatModel):
    """A Responses-only DeepSeek model; no Chat Completions or buffered fallback."""

    model: Literal["deepseek-flash", "deepseek-v4-pro"]
    api_key: SecretStr
    base_url: str = "https://api.deepseek.com"
    temperature: float = 0.5
    timeout: float = 60.0
    max_retries: int = 2
    client: Any = Field(default=None, exclude=True, repr=False)
    async_client: Any = Field(default=None, exclude=True, repr=False)

    @model_validator(mode="after")
    def create_clients(self):
        key = self.api_key.get_secret_value()

        def missing_key() -> str:
            raise MissingModelEnvironmentError(("DEEPSEEK_API_KEY",))

        async def missing_key_async() -> str:
            raise MissingModelEnvironmentError(("DEEPSEEK_API_KEY",))

        kwargs = {
            "base_url": self.base_url,
            "timeout": self.timeout,
            "max_retries": self.max_retries,
        }
        if self.client is None:
            self.client = openai.OpenAI(api_key=key if key.strip() else missing_key, **kwargs)
        if self.async_client is None:
            self.async_client = openai.AsyncOpenAI(api_key=key if key.strip() else missing_key_async, **kwargs)
        return self

    @property
    def _llm_type(self) -> str:
        return "deepseek-responses"

    @property
    def lc_secrets(self) -> dict[str, str]:
        return {"api_key": "DEEPSEEK_API_KEY"}

    @property
    def _identifying_params(self):
        return {"model_name": self.model}

    def bind_tools(self, tools, *, tool_choice=None, strict=None, **kwargs):
        converted = [convert_to_openai_tool(tool, strict=strict) for tool in tools]
        if tool_choice is not None:
            if tool_choice == "any":
                tool_choice = "required"
            elif isinstance(tool_choice, str) and tool_choice not in {
                "auto",
                "none",
                "required",
            }:
                tool_choice = {"type": "function", "name": tool_choice}
            elif isinstance(tool_choice, dict) and "function" in tool_choice:
                tool_choice = {
                    "type": "function",
                    "name": tool_choice["function"]["name"],
                }
            kwargs["tool_choice"] = tool_choice
        return self.bind(
            tools=[
                {"type": "function", **tool["function"]} if "function" in tool else tool
                for tool in converted
            ],
            **kwargs,
        )

    def _request(self, messages, stop=None, **kwargs):
        if stop:
            raise ValueError("DeepSeek Responses does not support stop sequences")
        effort = kwargs.pop("reasoning_effort", None)
        if effort is not None:
            kwargs["reasoning"] = {"effort": effort}
        return {
            "model": self.model,
            "input": _input_items(messages),
            "temperature": self.temperature,
            **kwargs,
            "stream": True,
        }

    def _stream(self, messages, stop=None, run_manager=None, **kwargs):
        events = _ResponseEvents(self.model)
        with self.client.responses.create(
            **self._request(messages, stop=stop, **kwargs)
        ) as stream:
            for event in stream:
                chunk = events.convert(event)
                if chunk is not None:
                    if run_manager:
                        run_manager.on_llm_new_token(chunk.text, chunk=chunk)
                    yield chunk
            if not events.terminal:
                raise ValueError(
                    "DeepSeek Responses stream ended before a terminal event"
                )

    async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
        events = _ResponseEvents(self.model)
        async with await self.async_client.responses.create(
            **self._request(messages, stop=stop, **kwargs)
        ) as stream:
            async for event in stream:
                chunk = events.convert(event)
                if chunk is not None:
                    if run_manager:
                        await run_manager.on_llm_new_token(chunk.text, chunk=chunk)
                    yield chunk
            if not events.terminal:
                raise ValueError(
                    "DeepSeek Responses stream ended before a terminal event"
                )

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        return generate_from_stream(
            self._stream(messages, stop=stop, run_manager=run_manager, **kwargs)
        )

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        return await agenerate_from_stream(
            self._astream(messages, stop=stop, run_manager=run_manager, **kwargs)
        )
