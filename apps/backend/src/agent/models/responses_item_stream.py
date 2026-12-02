"""Observe complete OpenAI Responses items before LangChain converts stream chunks."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from uuid import NAMESPACE_URL, uuid5

import httpx
import openai
from langchain_core.messages import AIMessage, ToolMessage
from openai.types.responses import ResponseStreamEvent


@dataclass(frozen=True, slots=True)
class OutputItemBoundary:
    response_id: str | None
    item_id: str | None
    index: int
    kind: str
    phase: str | None
    done: bool
    final_answer: bool = False
    call_id: str | None = None

    @property
    def can_receive(self) -> bool:
        return self.done and (
            self.kind == "reasoning" or self.kind == "message" and self.phase in {"commentary", "partial_answer"}
        )


@dataclass(frozen=True, slots=True)
class CompletedOutput:
    boundary: OutputItemBoundary
    item: dict

    @property
    def is_final(self) -> bool:
        return self.boundary.final_answer


class SamplingPreempted(Exception):
    def __init__(self, output: tuple[CompletedOutput, ...]):
        super().__init__("Sampling superseded")
        self.output = output


class ProviderStreamFailed(RuntimeError):
    def __init__(self, category: str, *, recoverable: bool = False):
        super().__init__(category)
        self.recoverable = recoverable
        self.output: tuple[CompletedOutput, ...] = ()


class ResponsesItems:
    """A single response's completed items, keyed by the official output index."""

    def __init__(self):
        self.response_id: str | None = None
        self.started: dict[int, str] = {}
        self.completed: dict[int, CompletedOutput] = {}

    def observe(self, event: ResponseStreamEvent) -> OutputItemBoundary | None:
        kind = event.type
        if kind in {"response.created", "response.completed", "response.failed", "response.incomplete"}:
            self.response_id = event.response.id
        if kind == "response.output_item.added":
            if event.item.id:
                self.started[event.output_index] = event.item.id
            return None
        if kind != "response.output_item.done":
            return None
        if event.output_index in self.completed:
            return None
        item = event.item.model_dump(mode="json", exclude_none=True)
        identity = item.get("id") or self.started.get(event.output_index)
        if identity:
            item["id"] = identity
        phase = item.get("phase")
        final = item["type"] == "message" and (
            phase == "final_answer" or not phase and any(
                (part.get("text") or part.get("refusal") or "").strip() for part in item.get("content", ())
            )
        )
        boundary = OutputItemBoundary(
            self.response_id, identity, event.output_index, item["type"], phase, True, final,
            item.get("call_id") if item.get("status") != "incomplete" else None,
        )
        self.completed[event.output_index] = CompletedOutput(boundary, item)
        return boundary

    def snapshot(self) -> tuple[CompletedOutput, ...]:
        return tuple(self.completed[key] for key in sorted(self.completed))


class _ObservedStream:
    def __init__(self, stream, observe: Callable[[OutputItemBoundary], Awaitable[bool]], drain_seconds: float):
        self.stream = stream
        self.observe = observe
        self.drain_seconds = drain_seconds

    async def __aenter__(self):
        self.events = await self.stream.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return await self.stream.__aexit__(exc_type, exc, traceback)

    async def __aiter__(self):
        progress = ResponsesItems()
        iterator = self.events.__aiter__()
        terminal = False
        try:
            async for event in iterator:
                point = progress.observe(event)
                if point is not None:
                    pending = await self.observe(point)
                    if point.can_receive and pending:
                        await self._drain(iterator, progress)
                        raise SamplingPreempted(progress.snapshot())
                terminal = terminal or self._terminal(event)
                yield event
            if not terminal:
                raise ProviderStreamFailed("responses_stream_disconnected", recoverable=True)
        except (httpx.TransportError, openai.APIConnectionError) as error:
            failure = ProviderStreamFailed("responses_stream_disconnected", recoverable=True)
            failure.output = progress.snapshot()
            raise failure from error
        except ProviderStreamFailed as error:
            error.output = progress.snapshot()
            raise

    async def _drain(self, iterator, progress: ResponsesItems) -> None:
        try:
            async with asyncio.timeout(self.drain_seconds):
                async for event in iterator:
                    point = progress.observe(event)
                    if point is not None and point.final_answer:
                        await self.observe(point)
                    if self._terminal(event):
                        return
        except (TimeoutError, httpx.TransportError, openai.APIConnectionError):
            return
        except ProviderStreamFailed as error:
            if not error.recoverable:
                raise

    @staticmethod
    def _terminal(event) -> bool:
        if event.type == "response.failed":
            code = getattr(event.response.error, "code", None)
            raise ProviderStreamFailed("responses_failed", recoverable=code in {"server_error", "rate_limit_exceeded"})
        if event.type == "response.incomplete":
            reason = getattr(event.response.incomplete_details, "reason", None)
            if reason == "content_filter":
                raise ProviderStreamFailed("responses_content_filtered", recoverable=True)
            return True
        if event.type == "error":
            raise ProviderStreamFailed("responses_error", recoverable=event.code in {"server_error", "rate_limit_exceeded"})
        return event.type == "response.completed"


class _ObservedResponses:
    def __init__(self, sdk, observe, drain_seconds, *, raw=False):
        self.sdk = sdk
        self.observe = observe
        self.drain_seconds = drain_seconds
        self.raw = raw

    async def create(self, **payload):
        stream = await self.sdk.create(**payload)
        if not payload.get("stream"):
            return stream
        if self.raw:
            return _ObservedRawResponse(stream, self.observe, self.drain_seconds)
        return _ObservedStream(stream, self.observe, self.drain_seconds)

    def __getattr__(self, name):
        return getattr(self.sdk, name)


class _ObservedRawResponse:
    def __init__(self, raw, observe, drain_seconds):
        self.raw = raw
        self.observe = observe
        self.drain_seconds = drain_seconds

    def parse(self):
        return _ObservedStream(self.raw.parse(), self.observe, self.drain_seconds)

    def __getattr__(self, name):
        return getattr(self.raw, name)


class ObservedOpenAI:
    """Delegate the official client, wrapping only streaming Responses creation."""

    def __init__(self, client, observe: Callable[[OutputItemBoundary], Awaitable[bool]], *, drain_seconds: float = 0.15):
        self.client = client
        self.observe = observe
        self.drain_seconds = drain_seconds
        self.responses = _ObservedResponses(client.responses, observe, drain_seconds)

    @property
    def with_raw_response(self):
        raw = self.client.with_raw_response
        return _ObservedClientRaw(raw, self.observe, self.drain_seconds)

    def __getattr__(self, name):
        return getattr(self.client, name)


class _ObservedClientRaw:
    def __init__(self, raw, observe, drain_seconds):
        self.raw = raw
        self.responses = _ObservedResponses(raw.responses, observe, drain_seconds, raw=True)

    def __getattr__(self, name):
        return getattr(self.raw, name)


def stopped_response(output: tuple[CompletedOutput, ...], *, preserve_final: bool = False):
    messages = []
    for completed in output:
        item = completed.item
        point = completed.boundary
        identity = point.item_id or str(uuid5(NAMESPACE_URL, f"{point.response_id}/item/{point.index}"))
        metadata: dict[str, Any] = {"collaboration_response": point.response_id}
        if point.kind == "function_call":
            if item.get("name") == "wait_agent":
                # The mailbox caused replanning before this passive wait ran.
                continue
            try:
                args = json.loads(item["arguments"])
            except (KeyError, ValueError):
                continue
            call_id = point.call_id
            if not isinstance(args, dict) or not call_id or not item.get("name"):
                continue
            messages.extend((
                AIMessage(
                    id=identity, content=[], tool_calls=[{"id": call_id, "name": item["name"], "args": args}],
                    response_metadata=metadata,
                ),
                ToolMessage(
                    id=str(uuid5(NAMESPACE_URL, identity + "/superseded")),
                    tool_call_id=call_id, content="Superseded before execution.", status="error",
                ),
            ))
        elif point.kind == "message":
            blocks = [
                {"type": "text", "text": part["text"], "id": identity}
                for part in item.get("content", ()) if part.get("type") == "output_text"
            ]
            if blocks or preserve_final and completed.is_final:
                messages.append(AIMessage(id=identity, content=blocks, response_metadata=metadata))
        elif point.kind == "reasoning":
            messages.append(AIMessage(id=identity, content=[item], response_metadata=metadata))
    return messages
