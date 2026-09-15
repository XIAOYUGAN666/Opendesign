from __future__ import annotations

import json
from uuid import UUID

import httpx
import pytest

from src.modules.knowledge.composition import MultimodalEmbeddingInput
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.integrations.openrouter_embeddings import (
    OpenRouterEmbeddingError,
    OpenRouterMultimodalEmbeddings,
)


@pytest.mark.asyncio
async def test_openrouter_sends_one_independent_multimodal_item_per_boundary() -> None:
    observed: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        observed.append(body)
        assert request.url == "https://openrouter.ai/api/v1/embeddings"
        assert request.headers["Authorization"] == "Bearer secret"
        return httpx.Response(
            200,
            json={
                "id": "emb-safe",
                "object": "list",
                "model": "google/gemini-embedding-2",
                "data": [
                    {"object": "embedding", "index": index, "embedding": [float(index)] * 3}
                    for index in range(len(body["input"]))
                ],
                "usage": {"prompt_tokens": 9, "total_tokens": 9},
            },
        )

    inputs = tuple(
        MultimodalEmbeddingInput.from_asset(
            UUID(int=index + 1),
            kind,
            b"png" + bytes([index]),
            "image/png",
            text=f"safe {kind}",
        )
        for index, kind in enumerate(("image", "chart", "table", "formula"))
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = OpenRouterMultimodalEmbeddings("secret", dimensions=3, batch_size=2, client=http)
        rows = await client.embed_assets(inputs)

    assert len(observed) == 2
    assert all(item["model"] == "google/gemini-embedding-2" for item in observed)
    assert all(item["dimensions"] == 3 for item in observed)
    assert all(item["encoding_format"] == "float" for item in observed)
    batch_inputs = [item["input"] for item in observed]
    assert all(isinstance(item, list) for item in batch_inputs)
    assert [len(item) for item in batch_inputs if isinstance(item, list)] == [2, 2]
    assert len(rows) == 4
    assert [row.attribution_id for row in rows] == [item.attribution_id for item in inputs]
    assert all(row.provider_request_id == "emb-safe" for row in rows)


@pytest.mark.asyncio
async def test_openrouter_maps_rate_limit_without_exposing_body() -> None:
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(429, headers={"retry-after": "2"}, text="private")
        )
    ) as http:
        client = OpenRouterMultimodalEmbeddings("secret", dimensions=3, client=http)
        with pytest.raises(OpenRouterEmbeddingError) as failure:
            await client.embed_assets(
                (MultimodalEmbeddingInput.from_asset(UUID(int=1), "image", b"png", "image/png"),)
            )
    assert failure.value.category == KnowledgeErrorCategory.OPENROUTER_RATE_LIMITED
    assert failure.value.retry_after == 2
    assert "private" not in str(failure.value)


@pytest.mark.asyncio
async def test_text_query_uses_same_multimodal_model_with_nonbatch_text_input() -> None:
    observed: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        observed.append(body)
        return httpx.Response(
            200,
            json={
                "data": [{"index": 0, "embedding": [0.1, 0.2, 0.3]}],
                "model": "google/gemini-embedding-2",
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        result = await OpenRouterMultimodalEmbeddings(
            "secret", dimensions=3, client=http
        ).embed_text_query("synthetic bridge")
    assert observed == [
        {
            "model": "google/gemini-embedding-2",
            "dimensions": 3,
            "encoding_format": "float",
            "input": "synthetic bridge",
            "provider": {"require_parameters": True},
        }
    ]
    assert result.values == (0.1, 0.2, 0.3)
