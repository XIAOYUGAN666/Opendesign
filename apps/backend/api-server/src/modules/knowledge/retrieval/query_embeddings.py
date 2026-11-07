"""Independent, bounded query embedding calls for the two production spaces."""

from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass
from typing import Literal

from src.modules.knowledge.composition import EmbeddingInput, EmbeddingPort
from src.modules.knowledge.retrieval.profile import RepresentationProfile
from src.modules.knowledge.retrieval.read_contracts import SearchRequest

DenseBranch = Literal["text_dense", "visual_dense"]


@dataclass(frozen=True, slots=True)
class QueryVector:
    branch: DenseBranch
    values: tuple[float, ...] | None
    failure: Literal["timeout", "unavailable"] | None = None


async def query_vectors(
    provider: EmbeddingPort,
    request: SearchRequest,
    query_index: int,
    profile: RepresentationProfile,
    image: tuple[str, bytes] | None,
) -> tuple[QueryVector, ...]:
    query = request.queries[query_index]
    if not query.text and image is None:
        return ()

    async def embed(branch: DenseBranch) -> QueryVector:
        visual = branch == "visual_dense"
        dimensions = profile.visual_dimensions if visual else profile.text_dimensions
        item = EmbeddingInput(
            id=f"query-{query_index}",
            text=query.text or None,
            image=image[1] if visual and image else None,
            mime_type=image[0] if visual and image else None,
        )
        try:
            method = provider.embed_visual if visual else provider.embed_text
            async with asyncio.timeout(20):
                result = await method((item,), query=True)
            values = result.vectors.get(item.id)
            if (
                values is None
                or len(values) != dimensions
                or not all(map(math.isfinite, values))
                or not any(values)
            ):
                return QueryVector(branch, None, "unavailable")
            return QueryVector(branch, values)
        except TimeoutError:
            return QueryVector(branch, None, "timeout")
        except Exception:  # noqa: BLE001 -- provider exception may contain query material.
            return QueryVector(branch, None, "unavailable")

    branches: tuple[DenseBranch, ...] = (
        ("text_dense", "visual_dense") if query.text else ("visual_dense",)
    )
    return tuple(await asyncio.gather(*(embed(branch) for branch in branches)))
