"""Private Beijing Model Studio HTTP adapter; content exists only during calls."""

from __future__ import annotations

import asyncio
import base64
import io
import math
import re
from typing import Any, cast

import httpx
from PIL import Image, UnidentifiedImageError
from pydantic import SecretStr

from src.modules.knowledge.composition import EmbeddingBatch, EmbeddingInput, RerankBatch
from src.modules.knowledge.provider_policy import BEIJING_PROFILE as PROFILE


class BailianProvider:
    def __init__(
        self,
        key: SecretStr,
        *,
        workspace_id: str,
        client: httpx.AsyncClient | None = None,
        retry_delay: float = 0.2,
    ) -> None:
        if not key.get_secret_value().strip() or not re.fullmatch(r"ws-[a-z0-9]+", workspace_id):
            raise ValueError("provider configuration unavailable")
        self._key = key
        self._base = f"https://{workspace_id}.cn-beijing.maas.aliyuncs.com/api/v1"
        self._client = client or httpx.AsyncClient(timeout=60, trust_env=False)
        self._retry_delay = retry_delay

    async def close(self) -> None:
        await self._client.aclose()

    async def _post(
        self, path: str, payload: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str | None]:
        for attempt in range(3):
            try:
                response = await self._client.post(
                    self._base + path,
                    json=payload,
                    headers={"Authorization": "Bearer " + self._key.get_secret_value()},
                )
                if response.is_success:
                    try:
                        data = response.json()
                        return (
                            (data, None)
                            if isinstance(data, dict)
                            else (None, "provider_output_invalid")
                        )
                    except ValueError:
                        return None, "provider_output_invalid"
                status = response.status_code
                category = (
                    "provider_auth_failed"
                    if status in (401, 403)
                    else "provider_rate_limited"
                    if status == 429
                    else "provider_unavailable"
                    if status >= 500
                    else "provider_request_invalid"
                )
                if status != 429 and status < 500:
                    return None, category
            except httpx.RequestError:
                category = "provider_unavailable"
            if attempt < 2:
                await asyncio.sleep(self._retry_delay * (2**attempt))
        return None, category

    @staticmethod
    def _unique(items: tuple[EmbeddingInput, ...]) -> None:
        if len({item.id for item in items}) != len(items):
            raise ValueError("input IDs must be unique")

    @staticmethod
    def _content(item: EmbeddingInput) -> dict[str, str] | None:
        if (
            item.image is not None
            and item.text is None
            and item.mime_type in ("image/png", "image/jpeg")
        ):
            return {
                "image": f"data:{item.mime_type};base64,"
                + base64.b64encode(item.image).decode("ascii")
            }
        if item.text and item.image is None:
            return {"text": item.text}
        return None

    @staticmethod
    def _invalid(item: EmbeddingInput, *, visual: bool) -> str | None:
        if (item.text is not None and len(item.text.encode("utf-8")) > 8192) or (
            item.image is not None and len(item.image) > 4_000_000
        ):
            return "provider_input_too_large"
        if item.image is not None:
            try:
                with Image.open(io.BytesIO(item.image)) as image:
                    if image.width * image.height > 20_000_000 or image.format != {
                        "image/png": "PNG",
                        "image/jpeg": "JPEG",
                    }.get(item.mime_type or ""):
                        return "provider_input_invalid"
                    image.verify()
            except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
                return "provider_input_invalid"
        content = BailianProvider._content(item)
        if content is None or (not visual and (item.text is None or item.image is not None)):
            return "provider_input_invalid"
        return None

    @staticmethod
    def _collect(
        items: tuple[EmbeddingInput, ...],
        data: dict[str, Any] | None,
        error: str | None,
        *,
        field: str,
        index_field: str,
        dimensions: int | None,
    ) -> tuple[dict[str, Any], dict[str, str]]:
        values: dict[str, Any] = {}
        failures = {item.id: error or "provider_output_missing" for item in items}
        output = data.get("output") if data else None
        rows = output.get(field) if isinstance(output, dict) else None
        if not isinstance(rows, list):
            if error is None:
                failures = {item.id: "provider_output_invalid" for item in items}
            return values, failures
        seen: set[int] = set()
        duplicated: set[int] = set()
        for row in rows:
            if not isinstance(row, dict):
                continue
            index = row.get(index_field)
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(items):
                continue
            key = items[index].id
            if index in seen or index in duplicated:
                duplicated.add(index)
                values.pop(key, None)
                failures[key] = "provider_output_invalid"
                continue
            seen.add(index)
            raw = row.get("embedding" if dimensions else "relevance_score")
            if dimensions:
                valid = (
                    isinstance(raw, list)
                    and len(raw) == dimensions
                    and all(
                        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
                        for v in raw
                    )
                )
                value: Any = tuple(float(v) for v in cast(list[float], raw)) if valid else None
            else:
                valid = (
                    isinstance(raw, (int, float))
                    and not isinstance(raw, bool)
                    and math.isfinite(raw)
                )
                value = float(cast(float, raw)) if valid else None
            if valid:
                values[key] = value
                failures.pop(key, None)
            else:
                failures[key] = "provider_output_invalid"
        return values, failures

    async def _embed(
        self, items: tuple[EmbeddingInput, ...], *, query: bool, visual: bool
    ) -> EmbeddingBatch:
        self._unique(items)
        vectors: dict[str, tuple[float, ...]] = {}
        failures: dict[str, str] = {}
        pending: list[EmbeddingInput] = []
        for item in items:
            error = self._invalid(item, visual=visual)
            if error:
                failures[item.id] = error
            else:
                pending.append(item)
        # Visual requests are individual: this bounds payload bytes and avoids mixed-modality failures.
        batches: list[tuple[EmbeddingInput, ...]] = []
        current: list[EmbeddingInput] = []
        size = 0
        for item in pending:
            item_size = len((item.text or "").encode("utf-8")) + len(item.image or b"") * 2
            if current and (visual or len(current) >= 10 or size + item_size > 8192):
                batches.append(tuple(current))
                current, size = [], 0
            current.append(item)
            size += item_size
        if current:
            batches.append(tuple(current))
        for batch in batches:
            if visual:
                payload = {
                    "model": PROFILE.visual_model,
                    "input": {"contents": [self._content(i) for i in batch]},
                    "parameters": {"dimension": PROFILE.visual_dimensions},
                }
                path = "/services/embeddings/multimodal-embedding/multimodal-embedding"
            else:
                payload = {
                    "model": PROFILE.text_model,
                    "input": {"texts": [i.text for i in batch]},
                    "parameters": {
                        "dimension": PROFILE.text_dimensions,
                        "text_type": "query" if query else "document",
                    },
                }
                path = "/services/embeddings/text-embedding/text-embedding"
            data, error = await self._post(path, payload)
            result, failed = self._collect(
                batch,
                data,
                error,
                field="embeddings",
                index_field="index" if visual else "text_index",
                dimensions=PROFILE.visual_dimensions if visual else PROFILE.text_dimensions,
            )
            vectors.update(result)
            failures.update(failed)
        return EmbeddingBatch(vectors, failures)

    async def embed_text(self, items: tuple[EmbeddingInput, ...], *, query: bool) -> EmbeddingBatch:
        return await self._embed(items, query=query, visual=False)

    async def embed_visual(
        self, items: tuple[EmbeddingInput, ...], *, query: bool
    ) -> EmbeddingBatch:
        return await self._embed(items, query=query, visual=True)

    async def rerank(
        self, query: EmbeddingInput, items: tuple[EmbeddingInput, ...], *, visual: bool
    ) -> RerankBatch:
        self._unique(items)
        failures: dict[str, str] = {}
        scores: dict[str, float] = {}
        query_error = self._invalid(query, visual=visual)
        if query_error:
            return RerankBatch(scores, {item.id: query_error for item in items})
        pending = []
        for item in items:
            error = self._invalid(item, visual=visual)
            if error:
                failures[item.id] = error
            else:
                pending.append(item)
        batches: list[tuple[EmbeddingInput, ...]] = []
        current: list[EmbeddingInput] = []
        size = 0
        for item in pending:
            item_size = len(item.image or b"") * 2 + len((item.text or "").encode("utf-8"))
            if current and (len(current) >= 10 or size + item_size > 8_000_000):
                batches.append(tuple(current))
                current, size = [], 0
            current.append(item)
            size += item_size
        if current:
            batches.append(tuple(current))
        for batch in batches:
            payload = {
                "model": PROFILE.visual_rerank_model if visual else PROFILE.rerank_model,
                "input": {
                    "query": self._content(query) if visual else query.text,
                    "documents": [self._content(item) if visual else item.text for item in batch],
                },
                "parameters": {"return_documents": False},
            }
            data, error = await self._post("/services/rerank/text-rerank/text-rerank", payload)
            result, failed = self._collect(
                batch, data, error, field="results", index_field="index", dimensions=None
            )
            scores.update(result)
            failures.update(failed)
        return RerankBatch(scores, failures)
