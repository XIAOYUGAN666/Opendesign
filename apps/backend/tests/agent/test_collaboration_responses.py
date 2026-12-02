"""Completed GPT Responses items, rather than deltas, control preemption."""

import asyncio
from types import SimpleNamespace

import pytest
from openai.types.responses import ResponseOutputItemAddedEvent, ResponseOutputItemDoneEvent

from src.agent.models.responses_item_stream import (
    ObservedOpenAI,
    ProviderStreamFailed,
    ResponsesItems,
    SamplingPreempted,
    stopped_response,
)


def item(kind="message", *, identity="msg_item", phase="commentary", text="Observed", name="sample_tool"):
    if kind == "message":
        return {
            "type": kind, "id": identity, "role": "assistant", "status": "completed",
            "phase": phase, "content": [{"type": "output_text", "text": text, "annotations": []}],
        }
    return {
        "type": "function_call", "id": identity, "name": name,
        "status": "completed", "call_id": "call_unique", "arguments": "{}",
    }


def added(index=0, **kwargs):
    return ResponseOutputItemAddedEvent.model_validate({
        "type": "response.output_item.added", "sequence_number": index, "output_index": index, "item": item(**kwargs),
    })


def done(index=0, **kwargs):
    value = item(**kwargs)
    if value["id"] is None:
        del value["id"]
        payload = added(index=index, identity="temp").item.model_copy(update={"id": None})
        return ResponseOutputItemDoneEvent.model_construct(
            type="response.output_item.done", sequence_number=index + 1, output_index=index, item=payload,
        )
    return ResponseOutputItemDoneEvent.model_validate({
        "type": "response.output_item.done", "sequence_number": index + 1, "output_index": index, "item": value,
    })


def outcome(kind="completed", reason=None):
    return SimpleNamespace(
        type="response." + kind,
        response=SimpleNamespace(
            id="resp_verified", incomplete_details=SimpleNamespace(reason=reason),
            error=SimpleNamespace(code=reason),
        ),
    )


class SDKStream:
    def __init__(self, events):
        self.events = events
        self.closed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        self.closed = True

    async def __aiter__(self):
        for event in self.events:
            if isinstance(event, asyncio.Event):
                await event.wait()
            elif isinstance(event, Exception):
                raise event
            else:
                yield event


async def instrument(events, callback):
    stream = SDKStream(events)

    async def create(**kwargs):
        assert kwargs["stream"] is True
        return stream

    sdk = SimpleNamespace(responses=SimpleNamespace(create=create))
    response = await ObservedOpenAI(sdk, callback, drain_seconds=0.05).responses.create(stream=True)
    return stream, response


async def test_item_done_replans_before_response_end():
    boundaries = []

    async def preempt(boundary):
        boundaries.append(boundary)
        return True

    stream, observed = await instrument([
        outcome("created"), added(), SimpleNamespace(type="response.output_text.delta"),
        done(), done(1, kind="function_call", identity="fc_1"), asyncio.Event(),
    ], preempt)
    with pytest.raises(SamplingPreempted) as pending:
        async with observed:
            async for _ in observed:
                pass
    assert stream.closed
    assert [(p.item_id, p.phase) for p in boundaries] == [("msg_item", "commentary")]
    retained = stopped_response(pending.value.output)
    assert retained[0].text == "Observed"
    assert retained[-1].status == "error"
    assert retained[-1].tool_call_id == retained[-2].tool_calls[0]["id"]


def test_preempted_passive_wait_does_not_become_a_tool_failure():
    response = ResponsesItems()
    response.observe(done())
    response.observe(done(1, kind="function_call", identity="fc_wait", name="wait_agent"))

    retained = stopped_response(response.snapshot())
    assert len(retained) == 1
    assert retained[0].text == "Observed"


def test_drain_omitted_item_id_preserves_identity():
    response = ResponsesItems()
    response.observe(outcome("created"))
    response.observe(added(identity="msg_real"))
    result = response.observe(done(identity=None))
    assert result.item_id == "msg_real"
    assert response.observe(done(identity=None)) is None
    assert stopped_response(response.snapshot())[0].id == "msg_real"


@pytest.mark.parametrize(("phase", "text", "final"), [
    ("final_answer", "", True), ("final_answer", " ", True), (None, "visible", True),
    (None, "", False), ("commentary", "visible", False),
])
def test_final_retained_defers_queue_only_mail(phase, text, final):
    response = ResponsesItems()
    response.observe(done(phase=phase, text=text))
    assert response.snapshot()[0].is_final is final


@pytest.mark.parametrize(("terminal", "reason", "recoverable"), [
    ("incomplete", "content_filter", True),
    ("failed", "server_error", True),
    ("failed", "invalid_prompt", False),
])
async def test_retryable_and_terminal_provider_outcomes(terminal, reason, recoverable):
    async def no_preempt(_):
        return False

    stream, observed = await instrument([outcome("created"), outcome(terminal, reason)], no_preempt)
    with pytest.raises(ProviderStreamFailed) as failed:
        async with observed:
            async for _ in observed:
                pass
    assert failed.value.recoverable is recoverable
    assert stream.closed
