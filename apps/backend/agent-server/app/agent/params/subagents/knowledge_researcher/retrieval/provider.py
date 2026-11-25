from __future__ import annotations

import os
import re
from math import isfinite
from typing import Protocol

import httpx
from pydantic import SecretStr

from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    DenseEncoding,
)


class QueryEmbeddings(Protocol):
    async def embed(self, query: str, encoding: DenseEncoding) -> list[float]: ...


class QueryReranker(Protocol):
    async def rerank(self, query: str, passages: list[str]) -> tuple[int, ...]: ...


class EmbeddingUnavailable(RuntimeError):
    pass


class RerankUnavailable(RuntimeError):
    pass


class ModelStudioQueries:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        key: SecretStr | None,
        workspace: str,
        rerank_model: str = "",
    ):
        if not re.fullmatch(r"ws-[a-z0-9]+", workspace):
            raise ValueError("invalid embedding workspace")
        self.client = client
        self.key = key
        self.base = f"https://{workspace}.cn-beijing.maas.aliyuncs.com/api/v1"
        self.rerank_model = rerank_model

    @classmethod
    def from_environment(cls, client: httpx.AsyncClient) -> ModelStudioQueries:
        key = os.environ.get("KNOWLEDGE_DASHSCOPE_API_KEY")
        rerank_model = os.environ.get("KNOWLEDGE_RERANK_MODEL", "").strip()
        return cls(
            client,
            key=SecretStr(key) if key else None,
            workspace=os.environ.get("KNOWLEDGE_BAILIAN_WORKSPACE_ID")
            or "ws-sxgonkqqich0792u",
            rerank_model="qwen3.7-text-rerank" if rerank_model == "qwen3-rerank" else rerank_model,
        )

    async def _post(self, endpoint: str, data: dict) -> dict:
        if self.key is None:
            raise ValueError("query provider is unavailable")
        response = await self.client.post(
            self.base + endpoint,
            json=data,
            headers={"Authorization": f"Bearer {self.key.get_secret_value()}"},
        )
        response.raise_for_status()
        value = response.json()
        if not isinstance(value, dict):
            raise ValueError("invalid query response")
        return value

    async def embed(self, query: str, encoding: DenseEncoding) -> list[float]:
        try:
            payload = await self._post(
                "/services/embeddings/text-embedding/text-embedding",
                {
                    "model": encoding.model,
                    "input": {"texts": [query]},
                    "parameters": {
                        "dimension": encoding.dimensions,
                        "text_type": encoding.query_task,
                    },
                },
            )
            values = payload["output"]["embeddings"][0]["embedding"]
            if (
                not isinstance(values, list)
                or len(values) != encoding.dimensions
                or not all(
                    type(value) in (int, float) and isfinite(value) for value in values
                )
            ):
                raise ValueError("invalid embedding vector")
            return [float(value) for value in values]
        except (httpx.HTTPError, KeyError, ValueError, TypeError, IndexError):
            raise EmbeddingUnavailable() from None

    async def rerank(self, query: str, passages: list[str]) -> tuple[int, ...]:
        try:
            value = await self._post(
                "/services/rerank/text-rerank/text-rerank",
                {
                    "model": self.rerank_model,
                    "input": {
                        "query": query[:1000],
                        "documents": [text[:480] for text in passages],
                    },
                    "parameters": {"return_documents": False, "top_n": len(passages)},
                },
            )
            order = tuple(item["index"] for item in value["output"]["results"])
            if any(
                type(index) is not int or not 0 <= index < len(passages)
                for index in order
            ):
                raise ValueError("invalid rerank index")
            return tuple(dict.fromkeys((*order, *range(len(passages)))))
        except (httpx.HTTPError, KeyError, ValueError, TypeError, IndexError):
            raise RerankUnavailable() from None
