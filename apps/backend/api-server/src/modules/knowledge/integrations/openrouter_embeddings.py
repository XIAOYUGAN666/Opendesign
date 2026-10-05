from __future__ import annotations

import base64
import hashlib
import math
from typing import Any

import httpx
from pydantic import SecretStr

from src.modules.knowledge.composition import (
    DenseEmbedding,
    EmbeddingUsage,
    MultimodalEmbeddingInput,
)
from src.modules.knowledge.enums import KnowledgeErrorCategory

_ENDPOINT = "https://openrouter.ai/api/v1/embeddings"


class OpenRouterEmbeddingError(RuntimeError):
    def __init__(self, category: KnowledgeErrorCategory, *, retry_after: int | None = None) -> None:
        self.category = category
        self.retry_after = retry_after
        super().__init__(category.value)


class OpenRouterMultimodalEmbeddings:
    def __init__(
        self,
        api_key: SecretStr | str,
        *,
        dimensions: int = 768,
        batch_size: int = 16,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if dimensions < 1 or batch_size < 1:
            raise ValueError("embedding dimensions and batch size must be positive")
        self.api_key = api_key.get_secret_value() if isinstance(api_key, SecretStr) else api_key
        self.model = "google/gemini-embedding-2"
        self.dimensions = dimensions
        self.batch_size = batch_size
        self.client = client

    async def embed_assets(
        self, inputs: tuple[MultimodalEmbeddingInput, ...]
    ) -> tuple[DenseEmbedding, ...]:
        if not inputs:
            return ()
        owns_client = self.client is None
        client = self.client or httpx.AsyncClient(
            timeout=httpx.Timeout(600, connect=10), trust_env=False
        )
        try:
            output: list[DenseEmbedding] = []
            for offset in range(0, len(inputs), self.batch_size):
                batch = inputs[offset : offset + self.batch_size]
                output.extend(await self._embed_batch(client, batch))
            return tuple(output)
        except OpenRouterEmbeddingError:
            raise
        except (httpx.TimeoutException, httpx.NetworkError):
            raise OpenRouterEmbeddingError(KnowledgeErrorCategory.OPENROUTER_UNAVAILABLE) from None
        except Exception:  # noqa: BLE001 -- response parsing must not expose provider data.
            raise OpenRouterEmbeddingError(KnowledgeErrorCategory.OPENROUTER_BATCH_FAILED) from None
        finally:
            if owns_client:
                await client.aclose()

    async def embed_text_query(self, query: str) -> DenseEmbedding:
        owns_client = self.client is None
        client = self.client or httpx.AsyncClient(
            timeout=httpx.Timeout(45, connect=10), trust_env=False
        )
        try:
            response = await client.post(
                _ENDPOINT,
                headers={"Authorization": "Bearer " + self.api_key},
                json={
                    "model": self.model,
                    "dimensions": self.dimensions,
                    "encoding_format": "float",
                    "input": query,
                    "provider": {"require_parameters": True},
                },
            )
            if response.status_code != 200:
                raise _http_error(response)
            payload: Any = response.json()
            rows = payload.get("data") if isinstance(payload, dict) else None
            if (
                not isinstance(rows, list)
                or len(rows) != 1
                or not isinstance(rows[0], dict)
                or rows[0].get("index") != 0
            ):
                raise OpenRouterEmbeddingError(KnowledgeErrorCategory.OPENROUTER_BATCH_FAILED)
            return DenseEmbedding(
                model=self.model,
                dimensions=self.dimensions,
                input_sha256=hashlib.sha256(query.encode("utf-8")).hexdigest(),
                values=_finite_vector(rows[0].get("embedding"), self.dimensions),
            )
        except OpenRouterEmbeddingError:
            raise
        except (httpx.TimeoutException, httpx.NetworkError):
            raise OpenRouterEmbeddingError(KnowledgeErrorCategory.OPENROUTER_UNAVAILABLE) from None
        except Exception:  # noqa: BLE001 -- no provider body escapes.
            raise OpenRouterEmbeddingError(KnowledgeErrorCategory.OPENROUTER_BATCH_FAILED) from None
        finally:
            if owns_client:
                await client.aclose()

    async def _embed_batch(
        self,
        client: httpx.AsyncClient,
        inputs: tuple[MultimodalEmbeddingInput, ...],
    ) -> tuple[DenseEmbedding, ...]:
        response = await client.post(
            _ENDPOINT,
            headers={"Authorization": "Bearer " + self.api_key},
            json={
                "model": self.model,
                "dimensions": self.dimensions,
                "encoding_format": "float",
                "input": [_provider_input(item) for item in inputs],
                "provider": {"require_parameters": True},
            },
        )
        if response.status_code != 200:
            raise _http_error(response)
        payload: Any = response.json()
        rows = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or len(rows) != len(inputs):
            raise OpenRouterEmbeddingError(KnowledgeErrorCategory.OPENROUTER_BATCH_FAILED)
        by_index = {row.get("index"): row for row in rows if isinstance(row, dict)}
        if set(by_index) != set(range(len(inputs))):
            raise OpenRouterEmbeddingError(KnowledgeErrorCategory.OPENROUTER_BATCH_FAILED)
        usage = _usage(payload.get("usage"))
        request_id = payload.get("id") or response.headers.get("x-request-id")
        return tuple(
            DenseEmbedding(
                attribution_id=item.attribution_id,
                model=self.model,
                dimensions=self.dimensions,
                input_sha256=item.input_sha256,
                values=_finite_vector(by_index[index].get("embedding"), self.dimensions),
                provider_request_id=request_id if isinstance(request_id, str) else None,
                usage=usage,
            )
            for index, item in enumerate(inputs)
        )


def _provider_input(item: MultimodalEmbeddingInput) -> dict[str, object]:
    content: list[dict[str, object]] = []
    if item.text:
        content.append({"type": "text", "text": item.text})
    encoded = base64.b64encode(item.asset_bytes).decode("ascii")
    content.append(
        {
            "type": "image_url",
            "image_url": {"url": f"data:{item.media_type};base64,{encoded}"},
        }
    )
    return {"content": content}


def _finite_vector(value: object, dimensions: int) -> tuple[float, ...]:
    if not isinstance(value, list) or len(value) != dimensions:
        raise OpenRouterEmbeddingError(KnowledgeErrorCategory.OPENROUTER_BATCH_FAILED)
    result = tuple(float(item) for item in value)
    if not all(math.isfinite(item) for item in result):
        raise OpenRouterEmbeddingError(KnowledgeErrorCategory.OPENROUTER_BATCH_FAILED)
    return result


def _http_error(response: httpx.Response) -> OpenRouterEmbeddingError:
    status = response.status_code
    if status in {401, 403}:
        category = KnowledgeErrorCategory.OPENROUTER_AUTH_FAILED
    elif status == 429:
        category = KnowledgeErrorCategory.OPENROUTER_RATE_LIMITED
    else:
        category = KnowledgeErrorCategory.OPENROUTER_UNAVAILABLE
    value = response.headers.get("retry-after", "")
    retry_after = int(value) if value.isdigit() else None
    return OpenRouterEmbeddingError(category, retry_after=retry_after)


def _usage(value: object) -> EmbeddingUsage | None:
    if not isinstance(value, dict):
        return None
    allowed = {
        key: value.get(key)
        for key in ("prompt_tokens", "total_tokens", "cost")
        if isinstance(value.get(key), (int, float))
    }
    return EmbeddingUsage.model_validate(allowed) if allowed else None
