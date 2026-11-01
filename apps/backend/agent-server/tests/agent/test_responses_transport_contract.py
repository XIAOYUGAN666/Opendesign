from __future__ import annotations

import base64
import hashlib
import json
import asyncio
from pathlib import Path
from typing import Any

import httpx
import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langchain_core.language_models.chat_models import BaseChatModel
import openai
from app.agent.params.model.deepseek_responses import DeepSeekResponses
from tests.fixtures.responses.wire import response_for_request


FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures" / "responses"
DEEPSEEK_TOOL_RESPONSE = json.loads(
    (FIXTURE_ROOT / "deepseek_reasoning_tool_response.json").read_text(
        encoding="utf-8"
    )
)
def _text_response(text: str = "done", *, model: str = "deepseek-flash") -> dict[str, Any]:
    return {
        "id": "resp_text",
        "object": "response",
        "created_at": 1793212800,
        "status": "completed",
        "model": model,
        "output": [
            {
                "id": "msg_text",
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [
                    {"type": "output_text", "text": text, "annotations": []}
                ],
            }
        ],
        "usage": {
            "input_tokens": 3,
            "input_tokens_details": {"cached_tokens": 0},
            "output_tokens": 1,
            "output_tokens_details": {"reasoning_tokens": 0},
            "total_tokens": 4,
        },
    }


def _model(
    *,
    provider: str,
    client: httpx.Client | None = None,
    async_client: httpx.AsyncClient | None = None,
) -> BaseChatModel:
    if provider == "deepseek":
        model_name = "deepseek-flash"
        base_url = "https://api.deepseek.com"
        api_key = "synthetic-deepseek-key"
    else:
        model_name = "gpt-6-luna"
        base_url = "https://api.openai.com/v1"
        api_key = "synthetic-openai-key"

    if provider == "deepseek":
        return DeepSeekResponses(
            model=model_name, api_key=api_key, max_retries=0,
            client=openai.OpenAI(api_key=api_key, base_url=base_url, http_client=client),
            async_client=openai.AsyncOpenAI(api_key=api_key, base_url=base_url, http_client=async_client),
        )
    return ChatOpenAI(
        model=model_name,
        base_url=base_url,
        api_key=api_key,
        use_responses_api=True,
        output_version="responses/v1",
        http_client=client,
        http_async_client=async_client,
        max_retries=0,
    )


def test_terra_catalog_sends_image_and_tools_via_responses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.agent.params.model import factory
    from app.agent.params.model.environment import ModelEnvironment

    requests: list[dict[str, Any]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/responses"
        requests.append(json.loads(request.content))
        return response_for_request(request, _text_response(model="gpt-6.1-terra"))

    client = httpx.Client(transport=httpx.MockTransport(respond))
    original_init = factory.init_chat_model

    def init_with_transport(model_id: str, **kwargs: Any) -> BaseChatModel:
        return original_init(model_id, http_client=client, max_retries=0, **kwargs)

    monkeypatch.setattr(factory, "init_chat_model", init_with_transport)
    model = factory.create_model(
        "openai:gpt-6.1-terra",
        ModelEnvironment(openai_api_key="fixture", deepseek_api_key="fixture"),
    )
    model.bind_tools(
        [{
            "type": "function",
            "name": "inspect_image",
            "description": "Inspect an image.",
            "parameters": {"type": "object", "properties": {}},
        }]
    ).bind(reasoning={"effort": "medium", "summary": "detailed"}).invoke(
        [
            HumanMessage(content=[
                {"type": "text", "text": "Inspect this image."},
                {"type": "image", "base64": "YWJj", "mime_type": "image/png"},
            ]),
            AIMessage(content="", tool_calls=[{
                "name": "inspect_image",
                "args": {},
                "id": "call-image",
                "type": "tool_call",
            }]),
            ToolMessage(content=[{
                "type": "image_url",
                "image_url": {"url": "data:image/png;base64,YWJj"},
            }], tool_call_id="call-image"),
        ]
    )

    assert len(requests) == 1
    payload = requests[0]
    assert payload["model"] == "gpt-6.1-terra"
    assert payload["store"] is False
    assert payload["include"] == ["reasoning.encrypted_content"]
    assert payload["reasoning"] == {"effort": "medium", "summary": "detailed"}
    assert payload["tools"][0]["name"] == "inspect_image"
    assert payload["input"][0]["content"][1] == {
        "type": "input_image",
        "image_url": "data:image/png;base64,YWJj",
    }
    tool_output = next(
        item for item in payload["input"] if item.get("type") == "function_call_output"
    )
    assert tool_output["call_id"] == "call-image"
    assert tool_output["output"] == [
        {"type": "input_image", "image_url": "data:image/png;base64,YWJj"}
    ]
    client.close()


@pytest.mark.parametrize("provider", ["openai", "deepseek"])
def test_responses_transport_serializes_mixed_tool_images_by_call_id(
    provider: str,
) -> None:
    requests: list[dict[str, Any]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/responses")
        requests.append(json.loads(request.content))
        return response_for_request(request, _text_response(model="gpt-6-luna" if provider == "openai" else "deepseek-flash"))

    client = httpx.Client(transport=httpx.MockTransport(respond))
    model = _model(provider=provider, client=client)
    first_bytes = bytes((0, 1, 2, 3, 254, 255))
    second_bytes = bytes((9, 8, 7, 6))
    first_data_url = "data:image/png;base64," + base64.b64encode(first_bytes).decode()
    second_data_url = "data:image/jpeg;base64," + base64.b64encode(second_bytes).decode()

    model.bind_tools(
        [
            {
                "type": "function",
                "name": "capture_a",
                "description": "Return the first view.",
                "parameters": {"type": "object", "properties": {}},
            },
            {
                "type": "function",
                "name": "capture_b",
                "description": "Return the second view.",
                "parameters": {"type": "object", "properties": {}},
            },
        ]
    ).invoke(
        [
            HumanMessage(content="Inspect both tool results."),
            AIMessage(
                content="",
                tool_calls=[
                    {"name": "capture_a", "args": {}, "id": "call-a", "type": "tool_call"},
                    {"name": "capture_b", "args": {}, "id": "call-b", "type": "tool_call"},
                ],
            ),
            ToolMessage(
                content=[
                    {"type": "text", "text": "before image"},
                    {"type": "image_url", "image_url": {"url": first_data_url}},
                    {"type": "text", "text": "after image"},
                ],
                tool_call_id="call-a",
            ),
            ToolMessage(
                content=[
                    {"type": "image_url", "image_url": {"url": second_data_url}}
                ],
                tool_call_id="call-b",
            ),
        ]
    )

    assert len(requests) == 1
    inputs = requests[0]["input"]
    outputs = [item for item in inputs if item.get("type") == "function_call_output"]
    assert [item["call_id"] for item in outputs] == ["call-a", "call-b"]
    assert outputs[0]["output"] == [
        {"type": "input_text", "text": "before image"},
        {"type": "input_image", "image_url": first_data_url},
        {"type": "input_text", "text": "after image"},
    ]
    assert outputs[1]["output"] == [
        {"type": "input_image", "image_url": second_data_url}
    ]
    assert hashlib.sha256(
        base64.b64decode(outputs[0]["output"][1]["image_url"].split(",", 1)[1])
    ).hexdigest() == hashlib.sha256(first_bytes).hexdigest()
    assert hashlib.sha256(
        base64.b64decode(outputs[1]["output"][0]["image_url"].split(",", 1)[1])
    ).hexdigest() == hashlib.sha256(second_bytes).hexdigest()
    assert "previous_response_id" not in requests[0]
    assert "conversation" not in requests[0]
    client.close()


@pytest.mark.parametrize(
    ("provider", "bind_kwargs", "expected_reasoning"),
    [
        (
            "openai",
            {"reasoning": {"effort": "high", "summary": "detailed"}},
            {"effort": "high", "summary": "detailed"},
        ),
        (
            "deepseek",
            {"reasoning_effort": "high"},
            {"effort": "high"},
        ),
    ],
)
def test_model_reasoning_selection_uses_provider_responses_fields(
    provider: str,
    bind_kwargs: dict[str, Any],
    expected_reasoning: dict[str, str],
) -> None:
    requests: list[dict[str, Any]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return response_for_request(request, _text_response())

    client = httpx.Client(transport=httpx.MockTransport(respond))
    _model(provider=provider, client=client).bind(**bind_kwargs).invoke(
        [HumanMessage(content="Use the selected reasoning effort.")]
    )

    assert requests[0]["reasoning"] == expected_reasoning
    if provider == "deepseek":
        assert "summary" not in requests[0]["reasoning"]
    client.close()


def test_deepseek_plaintext_reasoning_survives_stateless_tool_round_trip() -> None:
    requests: list[dict[str, Any]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        response = DEEPSEEK_TOOL_RESPONSE if len(requests) == 1 else _text_response()
        return response_for_request(request, response)

    client = httpx.Client(transport=httpx.MockTransport(respond))
    model = _model(provider="deepseek", client=client)
    user = HumanMessage(content="Inspect this image and then call a tool.")
    assistant_tool_call = model.invoke([user])
    assert assistant_tool_call.tool_calls[0]["id"] == "call_image_1"

    model.invoke(
        [
            user,
            assistant_tool_call,
            ToolMessage(content="The screenshot is ready.", tool_call_id="call_image_1"),
        ]
    )

    assert len(requests) == 2
    reasoning = [
        item
        for item in requests[1]["input"]
        if item.get("type") == "reasoning"
    ]
    assert reasoning == [
        {
            "id": "rs_deepseek_1",
            "type": "reasoning",
            "summary": [],
            "content": [
                {
                    "type": "reasoning_text",
                    "text": "I should inspect the returned image.",
                }
            ],
        }
    ]
    assert "previous_response_id" not in requests[1]
    assert "conversation" not in requests[1]
    client.close()


def test_openai_stateless_tool_round_trip_replays_encrypted_reasoning() -> None:
    requests: list[dict[str, Any]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        if len(requests) == 1:
            return response_for_request(request,
                {
                    "id": "resp_openai_tool",
                    "object": "response",
                    "created_at": 1793212800,
                    "status": "completed",
                    "model": "gpt-6-luna",
                    "output": [
                        {
                            "id": "rs_openai_1",
                            "type": "reasoning",
                            "summary": [],
                            "encrypted_content": "opaque-openai-reasoning",
                        },
                        {
                            "id": "fc_openai_1",
                            "type": "function_call",
                            "call_id": "call_openai_1",
                            "name": "inspect_image",
                            "arguments": "{}",
                        },
                    ],
                    "usage": {
                        "input_tokens": 5,
                        "input_tokens_details": {"cached_tokens": 0},
                        "output_tokens": 3,
                        "output_tokens_details": {"reasoning_tokens": 2},
                        "total_tokens": 8,
                    },
                }
            )
        return response_for_request(request, _text_response(model="gpt-6-luna"))

    client = httpx.Client(transport=httpx.MockTransport(respond))
    model = _model(provider="openai", client=client).model_copy(
        update={
            "store": False,
            "include": ["reasoning.encrypted_content"],
        }
    )
    user = HumanMessage(content="Inspect this image and then call a tool.")
    assistant_tool_call = model.invoke([user])
    model.invoke(
        [
            user,
            assistant_tool_call,
            ToolMessage(content="The screenshot is ready.", tool_call_id="call_openai_1"),
        ]
    )

    assert requests[0]["store"] is False
    assert requests[0]["include"] == ["reasoning.encrypted_content"]
    assert len(requests) == 2
    reasoning = [
        item
        for item in requests[1]["input"]
        if item.get("type") == "reasoning"
    ]
    assert reasoning == [
        {
            "id": "rs_openai_1",
            "type": "reasoning",
            "summary": [],
            "encrypted_content": "opaque-openai-reasoning",
        }
    ]
    assert "previous_response_id" not in requests[1]
    assert "conversation" not in requests[1]
    client.close()


def test_legacy_deepseek_reasoning_content_is_not_replayed_to_responses() -> None:
    requests: list[dict[str, Any]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return response_for_request(request, _text_response())

    client = httpx.Client(transport=httpx.MockTransport(respond))
    model = _model(provider="deepseek", client=client)
    model.invoke(
        [
            HumanMessage(content="Continue the old conversation."),
            AIMessage(
                content="",
                additional_kwargs={"reasoning_content": "legacy private reasoning"},
                tool_calls=[
                    {"name": "inspect_image", "args": {}, "id": "legacy-call"}
                ],
            ),
            ToolMessage(content="Screenshot captured.", tool_call_id="legacy-call"),
        ]
    )

    request_input = requests[0]["input"]
    assert not any(item.get("type") == "reasoning" for item in request_input)
    assert "legacy private reasoning" not in json.dumps(requests[0])
    assert not any("reasoning_content" in item for item in request_input)
    client.close()


def test_deepseek_stream_preserves_reasoning_tool_arguments_and_usage() -> None:
    requests: list[dict[str, Any]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        return response_for_request(request, DEEPSEEK_TOOL_RESPONSE)

    client = httpx.Client(
        transport=httpx.MockTransport(respond)
    )
    model = _model(provider="deepseek", client=client)

    chunks = list(model.stream([HumanMessage(content="Inspect the image.")]))
    assert chunks
    message = chunks[0]
    for chunk in chunks[1:]:
        message += chunk

    assert len(requests) == 1
    assert requests[0].get("stream") is True
    reasoning_blocks = [
        block for block in message.content if block.get("type") == "reasoning"
    ]
    assert len(reasoning_blocks) == 1
    assert reasoning_blocks[0].get("reasoning") == "I should inspect the returned image.", {
        "chunks": [chunk.model_dump() for chunk in chunks],
        "combined": message.model_dump(),
    }
    assert message.tool_calls == [
        {
            "name": "inspect_image",
            "args": {},
            "id": "call_image_1",
            "type": "tool_call",
        }
    ]
    assert message.usage_metadata == {
        "input_tokens": 18,
        "output_tokens": 7,
        "total_tokens": 25,
        "input_token_details": {"cache_read": 0},
        "output_token_details": {"reasoning": 6},
    }
    client.close()


def test_deepseek_ainvoke_and_astream_use_official_streaming_responses() -> None:
    async def exercise() -> None:
        requests: list[dict[str, Any]] = []

        async def respond(request: httpx.Request) -> httpx.Response:
            requests.append(json.loads(request.content))
            return response_for_request(request, DEEPSEEK_TOOL_RESPONSE)

        client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
        model = _model(provider="deepseek", async_client=client)
        messages = [HumanMessage(content="Inspect the image.")]

        invoked = await model.ainvoke(messages)
        streamed = [chunk async for chunk in model.astream(messages)]

        assert len(requests) == 2
        assert all(request.get("stream") is True for request in requests)
        assert invoked.tool_calls[0]["id"] == "call_image_1"
        assert "I should inspect the returned image." in str(invoked.content)
        assert streamed
        assert "I should inspect the returned image." == "".join(
            block.get("reasoning", "") for chunk in streamed for block in chunk.content
        )
        await client.aclose()

    asyncio.run(exercise())


def test_deepseek_failed_terminal_event_surfaces_provider_error() -> None:
    failed = {
        "id": "resp_failed",
        "object": "response",
        "created_at": 1793212800,
        "status": "failed",
        "model": "deepseek-flash",
        "output": [],
        "error": {
            "code": "synthetic_provider_failure",
            "message": "synthetic provider failure",
        },
    }
    client = httpx.Client(
        transport=httpx.MockTransport(lambda request: response_for_request(request, failed))
    )
    model = _model(provider="deepseek", client=client)

    with pytest.raises(ValueError, match="synthetic_provider_failure|synthetic provider failure"):
        model.invoke([HumanMessage(content="This request fails.")])

    client.close()
