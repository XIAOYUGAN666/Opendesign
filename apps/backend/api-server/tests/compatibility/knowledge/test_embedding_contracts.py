from __future__ import annotations

import math
import os

import pytest

pytestmark = [pytest.mark.compatibility, pytest.mark.provider_live]

if os.getenv("RUN_KNOWLEDGE_PROVIDER_LIVE") != "1":
    pytest.skip("set RUN_KNOWLEDGE_PROVIDER_LIVE=1", allow_module_level=True)

from tests.compatibility.knowledge.conftest import safe_probe
from tests.compatibility.knowledge.fixtures import ranking_inputs


def _vector(value, dimensions):
    assert isinstance(value, list) and len(value) == dimensions
    assert all(type(item) in {float, int} and math.isfinite(item) for item in value)
    assert sum(item * item for item in value) > 0
    return value


def test_openai_text_dense_dimensions(require_secret):
    __tracebackhide__ = True
    key = require_secret("OPENAI_API_KEY")
    with safe_probe("OpenAI embedding"):
        from langchain_openai import OpenAIEmbeddings

        embeddings = OpenAIEmbeddings(
            api_key=key,
            base_url="https://api.openai.com/v1",
            model="text-embedding-3-small",
            dimensions=1536,
            max_retries=0,
            request_timeout=60,
            check_embedding_ctx_length=False,
        )
        vectors = embeddings.embed_documents(["Synthetic steel beam load calculation."])
        assert len(vectors) == 1
        _vector(vectors[0], 1536)


def test_fastembed_bm25_sparse_output(tmp_path):
    __tracebackhide__ = True
    with safe_probe("FastEmbed BM25"):
        from fastembed import SparseTextEmbedding

        model = SparseTextEmbedding(model_name="Qdrant/bm25", cache_dir=str(tmp_path))
        vectors = list(model.embed(["Synthetic steel beam load calculation."]))
        assert len(vectors) == 1
        indices, values = vectors[0].indices.tolist(), vectors[0].values.tolist()
        assert indices and len(indices) == len(values)
        assert len(set(indices)) == len(indices) and all(i >= 0 for i in indices)
        assert all(math.isfinite(v) for v in values)


def _multimodal_inputs():
    import base64
    import io

    from PIL import Image, ImageDraw

    image = Image.new("RGB", (192, 192), "white")
    ImageDraw.Draw(image).rectangle((32, 32, 160, 160), fill="red")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    image_url = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
    text = {"type": "text", "text": "A red square on a white background."}
    picture = {"type": "image_url", "image_url": {"url": image_url}}
    return [{"content": [text]}, {"content": [picture]}, {"content": [text, picture]}]


def test_openrouter_text_image_mixed_dimensions(require_secret, record_property):
    __tracebackhide__ = True
    key = require_secret("OPENROUTER_API_KEY")
    with safe_probe("OpenRouter multimodal embedding"):
        import httpx

        inputs = _multimodal_inputs()
        with httpx.Client(timeout=httpx.Timeout(600, connect=10), trust_env=False) as client:
            response = client.post(
                "https://openrouter.ai/api/v1/embeddings",
                headers={"Authorization": "Bearer " + key},
                json={
                    "model": "google/gemini-embedding-2",
                    "dimensions": 768,
                    "encoding_format": "float",
                    "input": inputs,
                    "provider": {"require_parameters": True},
                },
            )
        record_property("embedding_http_status", response.status_code)
        assert response.status_code == 200
        body = response.json()
        assert body["object"] == "list" and len(body["data"]) == 3
        rows = sorted(body["data"], key=lambda row: row["index"])
        assert [row["index"] for row in rows] == [0, 1, 2]
        vectors = [_vector(row["embedding"], 768) for row in rows]
        for name, left, right in (
            ("text_image_cosine", vectors[0], vectors[1]),
            ("text_mixed_cosine", vectors[0], vectors[2]),
            ("image_mixed_cosine", vectors[1], vectors[2]),
        ):
            cosine = sum(a * b for a, b in zip(left, right, strict=True)) / math.sqrt(
                sum(v * v for v in left) * sum(v * v for v in right)
            )
            record_property(name, cosine)


def test_openrouter_fixed_image_text_ranking(require_secret, record_property):
    __tracebackhide__ = True
    with safe_probe("OpenRouter fixed multimodal ranking"):
        import httpx

        with httpx.Client(timeout=httpx.Timeout(600, connect=10), trust_env=False) as client:
            response = client.post(
                "https://openrouter.ai/api/v1/embeddings",
                headers={"Authorization": "Bearer " + require_secret("OPENROUTER_API_KEY")},
                json={
                    "model": "google/gemini-embedding-2",
                    "dimensions": 768,
                    "encoding_format": "float",
                    "input": ranking_inputs(),
                    "provider": {"require_parameters": True},
                },
            )
        record_property("ranking_http_status", response.status_code)
        assert response.status_code == 200
        rows = sorted(response.json()["data"], key=lambda row: row["index"])
        assert [row["index"] for row in rows] == list(range(9))
        vectors = [_vector(row["embedding"], 768) for row in rows]
        for group, offset in (("image", 3), ("mixed", 6)):
            for query in range(3):
                scores = []
                for target in range(3):
                    left, right = vectors[query], vectors[offset + target]
                    score = sum(a * b for a, b in zip(left, right, strict=True)) / math.sqrt(
                        sum(v * v for v in left) * sum(v * v for v in right)
                    )
                    scores.append(score)
                    record_property(f"{group}_cosine_{query}_{target}", score)
                record_property(f"{group}_top1_{query}", max(range(3), key=scores.__getitem__))
                assert scores[query] > max(
                    score for index, score in enumerate(scores) if index != query
                )


@pytest.mark.parametrize("failure", ["missing_auth", "missing_input"])
def test_openrouter_rejects_invalid_request_without_vectors(
    failure, require_secret, record_property
):
    __tracebackhide__ = True
    with safe_probe("OpenRouter synchronous error contract"):
        import httpx

        body = {"model": "google/gemini-embedding-2", "dimensions": 768}
        headers = {}
        if failure == "missing_auth":
            body["input"] = "Synthetic beam"
            expected_status = 401
        else:
            headers["Authorization"] = "Bearer " + require_secret("OPENROUTER_API_KEY")
            expected_status = 400
        with httpx.Client(timeout=30, trust_env=False) as client:
            response = client.post(
                "https://openrouter.ai/api/v1/embeddings", json=body, headers=headers
            )
        record_property("error_http_status", response.status_code)
        assert response.status_code == expected_status
        result = response.json()
        assert result["error"]["code"] == expected_status
        assert isinstance(result["error"]["message"], str) and result["error"]["message"]
        assert not result.get("data")
