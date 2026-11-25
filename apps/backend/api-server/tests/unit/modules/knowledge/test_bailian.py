from __future__ import annotations

import asyncio
import io
import json

import httpx
import pytest
from PIL import Image
from pydantic import SecretStr

from src.modules.knowledge.composition import EmbeddingInput
from src.modules.knowledge.indexing.profile import DenseEncoding, KnowledgeIndexProfile
from src.modules.knowledge.ingestion.compilation.contracts import CompilationTemplate
from src.modules.knowledge.integrations.bailian import BailianProvider
from src.modules.knowledge.provider_policy import BEIJING_PROFILE


def test_production_profile_binds_actual_text_envelope() -> None:
    from src.modules.knowledge.retrieval import profile as profiles

    profile = profiles.production_representation_profile()
    assert profile.chunk_budget == 1024
    assert profile.chunk_overlap == 128
    assert profile.chunk_encoding_name == "cl100k_base"
    assert profile.text_payload_byte_budget == 8064
    assert profile.sha256 != profile.model_copy(update={"text_payload_byte_budget": 8000}).sha256
    with pytest.raises(ValueError):
        type(profile).model_validate({**profile.model_dump(), "text_payload_byte_budget": 8065})


def test_shared_text_bound_preserves_decomposed_unicode_and_framing() -> None:
    from src.modules.knowledge.retrieval import profile as profiles

    assert profiles.text_payload_nfd_bytes("é") == 3
    assert profiles.text_payload_nfd_bytes("e\u0301") == 3
    assert profiles.text_embedding_token_bound("é") == 131
    for text in ("", "x" * 8064, "木" * 2688, "é" * 2688):
        item = EmbeddingInput(id="unit", text=text)
        assert BailianProvider._token_bound(item) == profiles.text_embedding_token_bound(text)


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


@pytest.mark.parametrize("boundary", ["batch", "retry"])
async def test_request_guard_stops_each_http_batch_or_retry(boundary):
    active = True
    requests = []

    def respond(request):
        nonlocal active
        requests.append(request)
        active = False
        if boundary == "retry":
            return httpx.Response(429)
        texts = json.loads(request.content)["input"]["texts"]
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

    async def guard():
        if not active:
            raise RuntimeError("operation attempt or watermark changed")

    api = provider(respond)
    try:
        with pytest.raises(RuntimeError, match="attempt or watermark changed"):
            await api.embed_text(
                tuple(EmbeddingInput(str(i), text="synthetic") for i in range(11)),
                query=False,
                guard=guard,
            )
        assert len(requests) == 1
    finally:
        await api.close()


async def test_request_guard_does_not_leak_between_concurrent_provider_calls():
    requests = []

    def respond(request):
        requests.append(json.loads(request.content)["input"]["texts"])
        return httpx.Response(
            200, json={"output": {"embeddings": [{"text_index": 0, "embedding": [0.1] * 2048}]}}
        )

    async def stopped():
        raise RuntimeError("this operation stopped")

    api = provider(respond)
    try:
        rejected, allowed = await asyncio.gather(
            api.embed_text(
                (EmbeddingInput("stopped", text="stopped"),), query=False, guard=stopped
            ),
            api.embed_text((EmbeddingInput("allowed", text="allowed"),), query=False),
            return_exceptions=True,
        )
        assert isinstance(rejected, RuntimeError)
        assert allowed.vectors["allowed"]
        assert requests == [["allowed"]]
    finally:
        await api.close()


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


async def test_text_token_limit_applies_per_row_and_keeps_batch_full() -> None:
    sizes = []

    def respond(request):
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
            tuple(EmbeddingInput(str(i), text="木" * 1000) for i in range(11)), query=False
        )
        assert len(result.vectors) == 11
        assert sizes == [10, 1]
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


async def test_exhausted_model_quota_is_distinguished_and_suppresses_repeat_requests() -> None:
    calls = []

    def respond(request):
        calls.append(json.loads(request.content)["model"])
        return httpx.Response(403, json={"code": "AllocationQuota.FreeTierOnly"})

    api = provider(respond)
    try:
        items = tuple(EmbeddingInput(str(i), text="A") for i in range(21))
        text = await api.embed_text(items, query=False)
        assert text.failures == dict.fromkeys(
            (item.id for item in items), "provider_quota_exhausted"
        )
        await api.embed_text(items[:1], query=True)
        visual = await api.embed_visual((EmbeddingInput("v", text="figure"),), query=True)
        assert visual.failures == {"v": "provider_quota_exhausted"}
        assert calls == ["text-embedding-v4", "qwen3-vl-embedding"]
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


async def test_rerank_token_budget_rejects_large_and_counts_query_per_document() -> None:
    batches = []

    def respond(request):
        body = json.loads(request.content)
        batches.append(len(body["input"]["documents"]))
        return httpx.Response(
            200,
            json={
                "output": {
                    "results": [{"index": i, "relevance_score": 0.5} for i in range(batches[-1])]
                }
            },
        )

    api = provider(respond)
    try:
        result = await api.rerank(
            EmbeddingInput("q", text="q" * 3000),
            tuple(EmbeddingInput(str(i), text="d" * 500) for i in range(10)),
            visual=False,
        )
        assert len(result.scores) == 10 and len(batches) > 1
        result = await api.rerank(
            EmbeddingInput("q", text="q"),
            (EmbeddingInput("too-long", text="x" * 4001),),
            visual=False,
        )
        assert result.failures == {"too-long": "provider_input_too_large"}
    finally:
        await api.close()


async def test_rerank_serialized_limit_counts_image_query_and_candidate() -> None:
    import random

    b = io.BytesIO()
    Image.frombytes("RGB", (1024, 1024), random.Random(42).randbytes(1024 * 1024 * 3)).save(
        b, format="PNG"
    )
    image = b.getvalue()
    api = provider(lambda request: pytest.fail("oversize request reached provider"))
    try:
        result = await api.rerank(
            EmbeddingInput("q", image=image, mime_type="image/png"),
            (EmbeddingInput("a", image=image, mime_type="image/png"),),
            visual=True,
        )
        assert result.failures == {"a": "provider_input_too_large"}
    finally:
        await api.close()


@pytest.mark.parametrize(
    "extra", [None, {}, {"text_index": 99}, {"text_index": True}, {"text_index": "0"}]
)
async def test_unassignable_response_row_invalidates_batch(extra) -> None:
    api = provider(
        lambda request: httpx.Response(
            200,
            json={"output": {"embeddings": [{"text_index": 0, "embedding": [0.1] * 2048}, extra]}},
        )
    )
    try:
        result = await api.embed_text((EmbeddingInput("a", text="A"),), query=True)
        assert not result.vectors and result.failures == {"a": "provider_output_invalid"}
    finally:
        await api.close()


async def test_safe_usage_and_retry_observation(caplog) -> None:
    attempts = 0

    def respond(request):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, json={"secret": "synthetic-unit-key"})
        return httpx.Response(
            200,
            json={
                "output": {"embeddings": [{"text_index": 0, "embedding": [0.1] * 2048}]},
                "usage": {
                    "input_tokens": 3,
                    "image_tokens": 2,
                    "total_tokens": 5,
                    "secret": "synthetic-unit-key",
                },
            },
        )

    api = provider(respond)
    try:
        result = await api.embed_text(
            (EmbeddingInput("a", text="private synthetic input"),), query=True
        )
        obs = result.observations[0]
        assert obs.model == "text-embedding-v4" and obs.request_count == 1 and obs.retry_count == 1
        assert obs.input_tokens == 3 and obs.image_tokens == 2 and obs.total_tokens == 5
        assert (
            "synthetic-unit-key" not in repr(obs) + caplog.text
            and "private synthetic input" not in repr(obs) + caplog.text
        )
    finally:
        await api.close()


@pytest.mark.parametrize("raw", [b"not json", b"[]"])
async def test_invalid_response_json_is_safe_failure(raw):
    api = provider(lambda request: httpx.Response(200, content=raw))
    try:
        result = await api.embed_text((EmbeddingInput("a", text="A"),), query=False)
        assert result.failures == {"a": "provider_output_invalid"}
    finally:
        await api.close()


async def test_missing_or_invalid_usage_is_unknown_not_zero() -> None:
    api = provider(
        lambda request: httpx.Response(
            200,
            json={
                "output": {"embeddings": [{"text_index": 0, "embedding": [0.1] * 2048}]},
                "usage": {"input_tokens": -1, "total_tokens": True},
            },
        )
    )
    try:
        result = await api.embed_text((EmbeddingInput("a", text="A"),), query=False)
        assert (
            result.observations[0].input_tokens is None
            and result.observations[0].total_tokens is None
        )
    finally:
        await api.close()


async def test_visual_query_and_document_use_same_official_default_payload() -> None:
    payloads = []

    def respond(request):
        payloads.append(json.loads(request.content))
        return httpx.Response(
            200, json={"output": {"embeddings": [{"index": 0, "embedding": [0.1] * 2560}]}}
        )

    api = provider(respond)
    try:
        item = (EmbeddingInput("a", text="synthetic"),)
        await api.embed_visual(item, query=True)
        await api.embed_visual(item, query=False)
        assert payloads[0] == payloads[1]
        assert (
            "instruct" not in payloads[0]["parameters"]
            and "text_type" not in payloads[0]["parameters"]
        )
    finally:
        await api.close()


@pytest.mark.parametrize(
    ("reject_large_group", "expected_sizes"),
    [(False, [10, 1]), (True, [10, 5, 5, 1])],
)
async def test_visual_batches_preserve_per_image_identity(reject_large_group, expected_sizes):
    sizes = []
    guard_calls = 0
    image = png()

    async def guard():
        nonlocal guard_calls
        guard_calls += 1

    def respond(request):
        payload = json.loads(request.content)
        count = len(payload["input"]["contents"])
        sizes.append(count)
        assert payload["parameters"]["enable_fusion"] is False
        if reject_large_group and count == 10:
            return httpx.Response(400)
        return httpx.Response(
            200,
            json={
                "output": {
                    "embeddings": [
                        {"index": index, "embedding": [float(index)] * 2560}
                        for index in reversed(range(count))
                    ]
                }
            },
        )

    api = provider(respond)
    try:
        result = await api.embed_visual(
            tuple(EmbeddingInput(str(i), image=image, mime_type="image/png") for i in range(11)),
            query=False,
            guard=guard,
        )
    finally:
        await api.close()
    assert sizes == expected_sizes and guard_calls == len(sizes)
    assert result.failures == {}
    assert [result.vectors[str(i)][0] for i in range(11)] == (
        [*range(5), *range(5), 0] if reject_large_group else [*range(10), 0]
    )


async def test_rerank_extra_index_invalidates_whole_batch() -> None:
    api = provider(
        lambda request: httpx.Response(
            200,
            json={
                "output": {
                    "results": [
                        {"index": 0, "relevance_score": 0.5},
                        {"index": 7, "relevance_score": 0.9},
                    ]
                }
            },
        )
    )
    try:
        result = await api.rerank(
            EmbeddingInput("q", text="query"), (EmbeddingInput("a", text="document"),), visual=False
        )
        assert result.scores == {} and result.failures == {"a": "provider_output_invalid"}
    finally:
        await api.close()


async def test_usage_aggregates_across_requests_and_failed_retry():
    attempts = 0

    def respond(request):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503)
        body = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "output": {
                    "embeddings": [
                        {"text_index": i, "embedding": [0.1] * 2048}
                        for i in range(len(body["input"]["texts"]))
                    ]
                },
                "usage": {"prompt_tokens": 3, "total_tokens": 3},
            },
        )

    api = provider(respond)
    try:
        result = await api.embed_text(
            tuple(EmbeddingInput(str(i), text="A") for i in range(11)), query=False
        )
        assert result.observations[0].request_count == 2 and result.observations[0].retry_count == 1
        assert result.observations[0].input_tokens == 6 and result.observations[0].total_tokens == 6
        assert result.observations[0].image_tokens is None
    finally:
        await api.close()


async def test_token_bound_accounts_for_unicode_canonical_expansion() -> None:
    api = provider(lambda request: pytest.fail("over-limit normalized text reached provider"))
    try:
        result = await api.rerank(
            EmbeddingInput("q", text="Q"),
            (EmbeddingInput("a", text="\u0344" * 1100),),
            visual=False,
        )
        assert result.failures == {"a": "provider_input_too_large"}
    finally:
        await api.close()


async def test_flash_defaults_and_text_only_multimodal_transport():
    encoding = DenseEncoding()
    assert (encoding.model, encoding.dimensions) == ("qwen3.7-text-embedding-flash", 1024)
    old = KnowledgeIndexProfile.model_validate({}).encoding
    assert (old.model, old.dimensions) == ("text-embedding-v4", 2048)
    model = CompilationTemplate(kind="page_index").model
    assert model == "qwen3.7-flash"
    assert BEIJING_PROFILE.rerank_model == "qwen3.7-text-rerank"

    def respond(request):
        assert request.url.path.endswith("/compatible-mode/v1/chat/completions")
        body = json.loads(request.content)
        assert body["messages"][0]["content"][0]["text"]
        assert body["enable_thinking"] is False
        fmt = body["response_format"]
        assert fmt["type"] == "json_schema"
        assert fmt["json_schema"]["strict"] is True
        assert fmt["json_schema"]["schema"]["properties"]["result"] == {"type": "string"}
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '{"result":"summary"}'}}]}
        )

    api = provider(respond)
    try:
        assert (
            await api.extract(model, "Summarize", "Timber", images=(), result_type="string")
            == '"summary"'
        )
    finally:
        await api.close()


async def test_flash_embedding_associates_reordered_indexed_rows():
    def respond(request):
        body = json.loads(request.content)
        assert body["input"]["texts"] == ["timber", "steel"]
        assert body["parameters"]["dimension"] == 1024
        return httpx.Response(
            200,
            json={
                "output": {
                    "embeddings": [
                        {"index": 1, "embedding": [2.0] * 1024},
                        {"index": 0, "embedding": [1.0] * 1024},
                    ]
                }
            },
        )

    api = provider(respond)
    try:
        result = await api.embed_dense(
            (EmbeddingInput("a", text="timber"), EmbeddingInput("b", text="steel")),
            encoding=DenseEncoding(),
            query=False,
        )
        assert result.vectors == {"a": (1.0,) * 1024, "b": (2.0,) * 1024}
        assert not result.failures
    finally:
        await api.close()
