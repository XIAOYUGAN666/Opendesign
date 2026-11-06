from __future__ import annotations

import asyncio
import io
import json

import httpx
import pytest
from PIL import Image
from pydantic import SecretStr

from src.modules.knowledge.composition import EmbeddingInput
from src.modules.knowledge.integrations.bailian import BailianProvider
from src.modules.knowledge.provider_policy import BEIJING_PROFILE


def png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (64, 64), "red").save(buffer, format="PNG")
    return buffer.getvalue()


def provider(handler):
    return BailianProvider(
        SecretStr("synthetic-unit-key"),
        workspace_id="ws-sxgonkqqich0792u",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        retry_delay=0,
    )


def test_beijing_profile_dimensions() -> None:
    assert BEIJING_PROFILE.text_dimensions == 2048
    assert BEIJING_PROFILE.visual_dimensions == 2560
    assert BEIJING_PROFILE.region == "cn-beijing"


async def test_reordered_result_keeps_identity() -> None:
    def respond(request):
        body = json.loads(request.content)
        assert body["parameters"]["dimension"] == 2048
        assert body["parameters"]["text_type"] == "query"
        return httpx.Response(
            200,
            json={
                "output": {
                    "embeddings": [
                        {"text_index": 1, "embedding": [0.2] * 2048},
                        {"text_index": 0, "embedding": [0.1] * 2048},
                    ]
                }
            },
        )

    api = provider(respond)
    try:
        result = await api.embed_text(
            (EmbeddingInput("a", text="A"), EmbeddingInput("b", text="B")), query=True
        )
        assert result.vectors["a"][0] == 0.1
        assert result.vectors["b"][0] == 0.2
        assert not result.failures
    finally:
        await api.close()


async def test_missing_duplicate_nonfinite_outputs_fail_item() -> None:
    api = provider(
        lambda request: httpx.Response(
            200,
            json={
                "output": {
                    "embeddings": [
                        {"text_index": 0, "embedding": [0.1] * 2048},
                        {"text_index": 0, "embedding": [0.2] * 2048},
                        {"text_index": 1, "embedding": ["NaN"] * 2048},
                    ]
                }
            },
        )
    )
    try:
        result = await api.embed_text(
            tuple(EmbeddingInput(str(i), text="synthetic") for i in range(3)), query=False
        )
        assert not result.vectors
        assert result.failures == {
            "0": "provider_output_invalid",
            "1": "provider_output_invalid",
            "2": "provider_output_missing",
        }
    finally:
        await api.close()


async def test_inline_image_no_local_url_or_log_bytes(caplog) -> None:
    def respond(request):
        body = json.loads(request.content)
        assert body["input"]["contents"][0]["image"].startswith("data:image/png;base64,")
        assert body["parameters"]["dimension"] == 2560
        assert "file:" not in str(body) and "127.0.0.1" not in str(body)
        return httpx.Response(
            200, json={"output": {"embeddings": [{"index": 0, "embedding": [0.1] * 2560}]}}
        )

    api = provider(respond)
    item = EmbeddingInput("picture", image=png(), mime_type="image/png")
    try:
        result = await api.embed_visual((item,), query=False)
        assert len(result.vectors["picture"]) == 2560
        assert "data:image" not in caplog.text and "synthetic-unit-key" not in caplog.text
        assert "PNG" not in repr(item)
    finally:
        await api.close()


async def test_rerank_reordered_and_missing_scores() -> None:
    def respond(request):
        body = json.loads(request.content)
        assert body["model"] == "qwen3-vl-rerank"
        assert body["input"]["documents"][0]["image"].startswith("data:image/png;base64,")
        assert body["parameters"]["return_documents"] is False
        return httpx.Response(
            200, json={"output": {"results": [{"index": 1, "relevance_score": 0.8}]}}
        )

    api = provider(respond)
    try:
        result = await api.rerank(
            EmbeddingInput("q", text="red square"),
            (
                EmbeddingInput("a", image=png(), mime_type="image/png"),
                EmbeddingInput("b", text="red"),
            ),
            visual=True,
        )
        assert result.scores == {"b": 0.8}
        assert result.failures == {"a": "provider_output_missing"}
    finally:
        await api.close()


async def test_batches_limit_count_and_retries_are_bounded() -> None:
    sizes = []
    attempts = 0

    def respond(request):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429)
        texts = json.loads(request.content)["input"]["texts"]
        sizes.append(len(texts))
        return httpx.Response(
            200,
            json={
                "output": {
                    "embeddings": [
                        {"text_index": i, "embedding": [0.1] * 2048} for i in range(len(texts))
                    ]
                }
            },
        )

    api = provider(respond)
    try:
        result = await api.embed_text(
            tuple(EmbeddingInput(str(i), text="A") for i in range(11)), query=False
        )
        assert len(result.vectors) == 11 and sizes == [10, 1] and attempts == 3
    finally:
        await api.close()


@pytest.mark.parametrize(
    "status,category",
    [(401, "provider_auth_failed"), (429, "provider_rate_limited"), (503, "provider_unavailable")],
)
async def test_provider_errors_are_safe_and_bounded(status, category) -> None:
    calls = 0

    def respond(request):
        nonlocal calls
        calls += 1
        return httpx.Response(status, json={"message": "private content synthetic-unit-key"})

    api = provider(respond)
    try:
        result = await api.embed_text((EmbeddingInput("a", text="sensitive input"),), query=False)
        assert result.failures == {"a": category}
        assert calls == (1 if status == 401 else 3)
    finally:
        await api.close()


async def test_cancellation_propagates() -> None:
    async def respond(request):
        raise asyncio.CancelledError

    api = provider(respond)
    try:
        with pytest.raises(asyncio.CancelledError):
            await api.embed_text((EmbeddingInput("a", text="A"),), query=False)
    finally:
        await api.close()


async def test_oversize_and_duplicate_inputs_never_call_cloud() -> None:
    def respond(request):
        pytest.fail("invalid input reached cloud")

    api = provider(respond)
    try:
        result = await api.embed_text((EmbeddingInput("large", text="x" * 8193),), query=False)
        assert result.failures == {"large": "provider_input_too_large"}
        with pytest.raises(ValueError, match="unique"):
            await api.embed_text(
                (EmbeddingInput("a", text="A"), EmbeddingInput("a", text="B")), query=False
            )
    finally:
        await api.close()


async def test_invalid_image_bytes_rejected_without_request() -> None:
    api = provider(lambda request: pytest.fail("invalid image reached cloud"))
    try:
        result = await api.embed_visual(
            (EmbeddingInput("bad", image=b"not an image", mime_type="image/png"),), query=False
        )
        assert result.failures == {"bad": "provider_input_invalid"}
    finally:
        await api.close()
