from __future__ import annotations

import asyncio
import os
from collections import OrderedDict
from collections.abc import Callable
from contextlib import AbstractContextManager, asynccontextmanager, nullcontext
from datetime import UTC, datetime
from itertools import zip_longest
from uuid import UUID
from weakref import WeakValueDictionary

import httpx
from pydantic import ValidationError
from qdrant_client import AsyncQdrantClient
from qdrant_client import models as q
from qdrant_client.http.exceptions import ApiException

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    PublicationSnapshotView,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.filters import (
    LibraryScope,
    libraries,
    location_conditions,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.models import (
    ExactLocation,
    LocatedChunk,
    RecallMode,
    RetrievalFailure,
    RetrievalResult,
    SearchInput,
    SearchTarget,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.provider import (
    EmbeddingUnavailable,
    ModelStudioQueries,
    QueryEmbeddings,
    QueryReranker,
    RerankUnavailable,
)

CHUNK_FIELDS = (
    "chunk_id",
    "knowledge_base_id",
    "document_id",
    "source_revision_id",
    "canonical_revision_id",
    "document_name",
    "section_path",
    "source_locations",
    "block_type",
    "ordinal",
    "preview",
)
QDRANT_ERRORS = (ApiException, httpx.HTTPError, OSError, TimeoutError, ValidationError)


def hit(
    point, library: LibraryScope, rank: int, target: SearchTarget
) -> LocatedChunk | None:
    payload = point.payload or {}
    try:
        revision_id = UUID(str(payload.get("canonical_revision_id")))
        member = library.members.get(revision_id)
        if (
            member is None
            or any(
                str(payload.get(key)) != str(getattr(member, key))
                for key in ("source_revision_id", "document_id", "knowledge_base_id")
            )
            or target.document_ids
            and member.document_id not in target.document_ids
        ):
            return None
        return LocatedChunk.model_validate(
            {
                **{
                    key: payload[key]
                    for key in CHUNK_FIELDS
                    if key in payload and key != "preview"
                },
                "point_id": point.id,
                "library_rank": rank,
                "score": getattr(point, "score", None),
                "excerpt": payload.get("preview", "") or "",
            }
        )
    except (ValueError, TypeError):
        return None


class DirectRetrieval:
    def __init__(
        self,
        client: AsyncQdrantClient,
        embeddings: QueryEmbeddings,
        *,
        reranker: QueryReranker | None = None,
        concurrency: int = 8,
        measure: Callable[[str], AbstractContextManager[None]] | None = None,
    ) -> None:
        self.client = client
        self.embeddings = embeddings
        self.reranker = reranker
        self.slots = asyncio.Semaphore(concurrency)
        self.measure = measure or (lambda _phase: nullcontext())
        self._cache: OrderedDict[tuple[UUID, RecallMode, str, str], RetrievalResult] = OrderedDict()
        self._query_locks: WeakValueDictionary[tuple[UUID, RecallMode, str, str], asyncio.Lock] = (
            WeakValueDictionary()
        )

    @staticmethod
    def require_current(snapshot: PublicationSnapshotView) -> None:
        if snapshot.expires_at <= datetime.now(UTC):
            raise KnowledgeSearchClientError("research_context_expired")

    async def _embed_query(self, query: str, library: LibraryScope) -> list[float]:
        async with self.slots:
            with self.measure("embedding"):
                return await self.embeddings.embed(query, library.index.profile.encoding)

    async def ranked(
        self,
        library: LibraryScope,
        target: SearchTarget,
        query: str,
        mode: RecallMode,
        *,
        vector: list[float] | None = None,
        group: bool = False,
        limit: int = 12,
        fields: tuple[str, ...] = CHUNK_FIELDS,
        extra: tuple = (),
    ):
        scope = library.scope(target, extra=extra)
        text = q.TextQuery(text=query)
        kwargs = dict(
            collection_name=library.index.collection,
            query_filter=scope,
            with_payload=list(fields),
            with_vectors=False,
            limit=limit,
        )
        if mode == "hybrid":
            kwargs.update(
                query=q.FusionQuery(fusion=q.Fusion.RRF),
                prefetch=[
                    q.Prefetch(
                        query=text,
                        filter=scope,
                        using="search_text",
                        params=library.idf(),
                        limit=max(48, limit),
                    ),
                    q.Prefetch(
                        query=vector, filter=scope, using="dense", limit=max(48, limit)
                    ),
                ],
            )
        elif mode == "lexical":
            kwargs.update(query=text, using="search_text", search_params=library.idf())
        else:
            kwargs.update(query=vector, using="dense")
        async with self.slots:
            with self.measure("qdrant_recall"):
                if group:
                    result = await self.client.query_points_groups(
                        group_by="document_id", group_size=1, **kwargs
                    )
                    return tuple(point for row in result.groups for point in row.hits)
                result = await self.client.query_points(**kwargs)
                return tuple(result.points)

    async def search(
        self,
        snapshot: PublicationSnapshotView,
        request: SearchInput,
        mode: RecallMode,
        *,
        location: ExactLocation | None = None,
    ) -> tuple[RetrievalResult, ...]:
        self.require_current(snapshot)
        selected = libraries(snapshot, request.target)
        options = (request.model_dump_json(exclude={"queries"}), location.model_dump_json() if location else None)
        predicates = tuple(location_conditions(location)) if location else ()

        async def recall(query: str) -> RetrievalResult:
            key = (snapshot.id, mode, options, query)
            lock = self._query_locks.setdefault(key, asyncio.Lock())
            async with lock:
                self.require_current(snapshot)
                if key in self._cache:
                    self._cache.move_to_end(key)
                    return self._cache[key]
                vectors: dict[tuple[str, str], asyncio.Task[list[float]]] = {}
                if mode != "lexical":
                    for library in selected:
                        space = (library.index.dense_space_id, query)
                        if space not in vectors:
                            vectors[space] = asyncio.create_task(self._embed_query(query, library))
                try:
                    result = await self._search_query(query, selected, request, mode, vectors, predicates)
                    if result.status == "complete":
                        self._cache[key] = result
                        if len(self._cache) > 64:
                            self._cache.popitem(last=False)
                    return result
                finally:
                    for work in vectors.values():
                        if not work.done():
                            work.cancel()
                    await asyncio.gather(*vectors.values(), return_exceptions=True)

        return tuple(await asyncio.gather(*(recall(query) for query in request.queries)))

    async def _search_query(
        self, query, selected, request, mode, vectors, predicates
    ) -> RetrievalResult:
        async def recall(library):
            actual_mode = mode
            vector = None
            failures = []
            if mode != "lexical":
                try:
                    vector = await vectors[(library.index.dense_space_id, query)]
                except (EmbeddingUnavailable, TimeoutError):
                    failures.append(
                        RetrievalFailure(
                            knowledge_base_id=library.id, code="embedding_unavailable"
                        )
                    )
                    if mode == "semantic":
                        return (), failures, False
                    actual_mode = "lexical"
            try:
                points = await self.ranked(
                    library,
                    request.target,
                    query,
                    actual_mode,
                    vector=vector,
                    group=request.group_by_document,
                    limit=request.limit,
                    extra=predicates,
                )
            except QDRANT_ERRORS:
                failures.append(
                    RetrievalFailure(
                        knowledge_base_id=library.id, code="qdrant_unavailable"
                    )
                )
                return (), failures, False
            return (
                tuple(
                    result
                    for rank, point in enumerate(points, 1)
                    if (
                        request.minimum_score is None
                        or point.score >= request.minimum_score
                    )
                    and (result := hit(point, library, rank, request.target))
                    is not None
                ),
                failures,
                True,
            )

        results = await asyncio.gather(*(recall(library) for library in selected))
        failures = [issue for _, errors, _ in results for issue in errors]
        unique: dict[tuple[UUID, UUID], LocatedChunk] = {}
        for group in zip_longest(*(hits for hits, _, _ in results)):
            for item in group:
                if item is not None:
                    key = (
                        (item.document_id, item.document_id)
                        if request.group_by_document
                        else (item.canonical_revision_id, item.chunk_id)
                    )
                    unique.setdefault(key, item)
        hits = list(unique.values())[
            : max(48, request.limit) if self.reranker else request.limit
        ]
        if self.reranker and len(hits) > 1:
            try:
                ranking = await self.reranker.rerank(
                    query, [item.excerpt for item in hits]
                )
                hits = [hits[index] for index in ranking]
            except (RerankUnavailable, TimeoutError):
                failures.append(RetrievalFailure(code="rerank_unavailable"))
        return RetrievalResult(
            query=query,
            hits=tuple(hits[: request.limit]),
            failures=tuple(failures),
            status=(
                "partial"
                if any(success for _, _, success in results)
                else "unavailable"
            )
            if failures
            else "complete",
        )

    async def locate(
        self, snapshot: PublicationSnapshotView, location: ExactLocation
    ) -> RetrievalResult:
        self.require_current(snapshot)
        selected = libraries(snapshot, location.target)
        predicates = location_conditions(location)

        async def scan(library):
            try:
                async with self.slots:
                    points, _ = await self.client.scroll(
                        library.index.collection,
                        scroll_filter=library.scope(location.target, extra=predicates),
                        limit=12,
                        with_payload=list(CHUNK_FIELDS),
                        with_vectors=False,
                    )
                return tuple(
                    item
                    for rank, point in enumerate(points, 1)
                    if (item := hit(point, library, rank, location.target)) is not None
                ), None
            except QDRANT_ERRORS:
                return (), RetrievalFailure(
                    knowledge_base_id=library.id, code="qdrant_unavailable"
                )

        results = await asyncio.gather(*(scan(library) for library in selected))
        failures = tuple(failure for _, failure in results if failure is not None)
        return RetrievalResult(
            query="",
            hits=tuple(item for hits, _ in results for item in hits)[:12],
            failures=failures,
            status=("unavailable" if len(failures) == len(selected) else "partial")
            if failures
            else "complete",
        )


@asynccontextmanager
async def open_direct_retrieval(
    *, measure: Callable[[str], AbstractContextManager[None]] | None = None
):
    async with httpx.AsyncClient(timeout=25, trust_env=False) as http:
        provider = ModelStudioQueries.from_environment(http)
        client = AsyncQdrantClient(
            url=os.environ.get("KNOWLEDGE_QDRANT_URL", "http://127.0.0.1:6333"),
            api_key=os.environ.get("KNOWLEDGE_QDRANT_READ_KEY") or None,
            timeout=20,
        )
        try:
            yield DirectRetrieval(
                client,
                provider,
                reranker=provider if provider.rerank_model else None,
                measure=measure,
            )
        finally:
            await client.close()
