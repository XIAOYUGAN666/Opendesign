from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import date, timedelta
from itertools import zip_longest
from typing import Literal
from uuid import UUID

from pydantic import Field
from qdrant_client import models as q

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    CompilationSource,
    DocumentArtifactsRequest,
    PublicationSnapshotView,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import (
    QDRANT_ERRORS,
    DirectRetrieval,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import (
    EvidenceRead,
    EvidenceSession,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.filters import (
    any_id,
    libraries,
    match,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.models import (
    Query,
    RetrievalModel,
    SearchInput,
    SearchTarget,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.provider import (
    EmbeddingUnavailable,
)


class ArtifactSearch(RetrievalModel):
    query: Query | None = None
    target: SearchTarget = Field(default_factory=SearchTarget)
    parent_id: UUID | None = None
    slug: str | None = Field(default=None, max_length=200)
    date_from: date | None = None
    date_to: date | None = None
    limit: int = Field(default=8, ge=1, le=20)


class DocumentOutline(RetrievalModel):
    document_id: UUID
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=20, ge=1, le=80)


class ArtifactMatch(RetrievalModel):
    knowledge_base_id: UUID
    record_id: UUID
    version_id: UUID | None = None
    canonical_revision_id: UUID | None = None
    source_revision_id: UUID | None = None
    role: str
    title: str
    from_id: UUID | None = None
    to_id: UUID | None = None


_FIELDS = (
    "knowledge_base_id",
    "record_id",
    "artifact_version_id",
    "canonical_revision_id",
    "source_revision_id",
    "role",
    "title",
    "from_id",
    "to_id",
)


class ArtifactRetrieval:
    def __init__(self, engine: DirectRetrieval, evidence: EvidenceSession) -> None:
        self.engine = engine
        self.evidence = evidence

    async def outline(
        self, request: DocumentOutline, kind: Literal["page_index", "graph"]
    ):
        snapshot = await self.evidence.snapshot()
        member = next(
            (
                item
                for item in snapshot.members
                if item.document_id == request.document_id
                and item.metadata_revision is not None
            ),
            None,
        )
        if member is None:
            return {"status": "unavailable", "items": []}
        result = await self.evidence.authority.document_artifacts(
            snapshot.id,
            DocumentArtifactsRequest(
                correlation=self.evidence.correlation,
                canonical_revision_id=member.canonical_revision_id,
                source_revision_id=member.source_revision_id,
                kind=kind,
                limit=request.limit,
                offset=request.offset,
            ),
        )
        return result.model_dump(mode="json", by_alias=True)

    async def _points(
        self,
        snapshot: PublicationSnapshotView,
        kind: str,
        request: ArtifactSearch,
        *,
        variant: Literal["library", "document"],
        filters: tuple = (),
        dense: bool = False,
    ) -> tuple[list[ArtifactMatch], list[str]]:
        self.engine.require_current(snapshot)
        selections = libraries(snapshot, request.target)
        conditions = list(filters)
        if request.parent_id:
            conditions.append(match("parent_id", str(request.parent_id)))
        if request.slug:
            conditions.append(match("slug", request.slug))
        if request.date_from or request.date_to:
            dates = {}
            if request.date_from:
                dates["gte"] = f"{request.date_from.isoformat()}T00:00:00Z"
            if request.date_to and request.date_to < date.max:
                dates["lt"] = (
                    f"{(request.date_to + timedelta(days=1)).isoformat()}T00:00:00Z"
                )
            conditions.append(
                q.FieldCondition(key="date", range=q.DatetimeRange(**dates))
            )

        scopes = []
        for library in selections:
            if variant == "document":
                scopes.append(
                    (
                        library,
                        library.index.collection,
                        library.scope(request.target, kind, extra=conditions),
                        None,
                        True,
                    )
                )
                continue
            grouped = defaultdict(list)
            for item in snapshot.artifacts:
                if item.knowledge_base_id == library.id and item.kind == kind:
                    grouped[(item.collection, item.encoding_id)].append(
                        str(item.version_id)
                    )
            for (collection, encoding), points in grouped.items():
                required = [
                    match("knowledge_base_id", str(library.id)),
                    match("kind", kind),
                    match("scope", "library"),
                    match("encoding_id", encoding),
                    q.HasIdCondition(has_id=points),
                    *conditions,
                ]
                if request.target.document_ids:
                    required.append(
                        any_id("source_document_ids", request.target.document_ids)
                    )
                scopes.append(
                    (
                        library,
                        collection,
                        q.Filter(must=required),
                        set(points),
                        encoding == library.index.encoding_id,
                    )
                )

        vectors = {}
        failures = []

        async def query_scope(library, collection, scope, allowed, compatible):
            try:
                if not request.query:
                    async with self.engine.slots:
                        result, _ = await self.engine.client.scroll(
                            collection,
                            scroll_filter=scope,
                            limit=request.limit,
                            with_payload=list(_FIELDS),
                            with_vectors=False,
                        )
                else:
                    kwargs = {
                        "query": q.TextQuery(text=request.query),
                        "using": "search_text",
                        "search_params": q.SearchParams(
                            idf=q.IdfCorpusParams(corpus=scope)
                        ),
                    }
                    if dense and compatible:
                        key = library.index.dense_space_id
                        if key not in vectors:
                            vectors[key] = asyncio.create_task(
                                self.engine._embed_query(request.query, library)
                            )
                        try:
                            vector = await vectors[key]
                        except (EmbeddingUnavailable, TimeoutError):
                            failures.append("embedding_unavailable")
                        else:
                            kwargs = {
                                "query": q.FusionQuery(fusion=q.Fusion.RRF),
                                "prefetch": [
                                    q.Prefetch(
                                        query=q.TextQuery(text=request.query),
                                        using="search_text",
                                        filter=scope,
                                        limit=24,
                                        params=q.SearchParams(
                                            idf=q.IdfCorpusParams(corpus=scope)
                                        ),
                                    ),
                                    q.Prefetch(
                                        query=vector,
                                        using="dense",
                                        filter=scope,
                                        limit=24,
                                    ),
                                ],
                            }
                    async with self.engine.slots:
                        response = await self.engine.client.query_points(
                            collection,
                            query_filter=scope,
                            limit=request.limit,
                            with_payload=list(_FIELDS),
                            with_vectors=False,
                            **kwargs,
                        )
                    result = response.points
                hits = []
                for point in result:
                    p = point.payload or {}
                    if p.get("knowledge_base_id") != str(library.id):
                        continue
                    if allowed is not None:
                        if str(point.id) not in allowed or p.get(
                            "artifact_version_id"
                        ) != str(point.id):
                            continue
                    else:
                        member = library.members.get(
                            UUID(str(p.get("canonical_revision_id")))
                        )
                        if member is None or p.get("source_revision_id") != str(
                            member.source_revision_id
                        ):
                            continue
                    hits.append(
                        ArtifactMatch(
                            **{
                                key: p[key]
                                for key in _FIELDS
                                if key in p and key != "artifact_version_id"
                            },
                            version_id=p.get("artifact_version_id"),
                        )
                    )
                return hits
            except (*QDRANT_ERRORS, ValueError, TypeError):
                failures.append("qdrant_unavailable")
                return []

        groups = await asyncio.gather(*(query_scope(*scope) for scope in scopes))
        merged = [
            item for rank in zip_longest(*groups) for item in rank if item is not None
        ]
        return merged[: request.limit], list(dict.fromkeys(failures))

    async def _resolve(
        self, snapshot, kind: str, hits: list[ArtifactMatch], failures: list[str]
    ) -> list[dict]:
        records = {}
        library_hits = [hit for hit in hits if hit.version_id is not None]
        for hit, page in zip(
            library_hits,
            await asyncio.gather(
                *(
                    self.evidence.authority.library_artifact(
                        snapshot.id, hit.version_id, self.evidence.correlation
                    )
                    for hit in library_hits
                ),
                return_exceptions=True,
            ),
            strict=True,
        ):
            if (
                isinstance(page, KnowledgeSearchClientError)
                and page.code == "artifact_unavailable"
            ):
                failures.append(page.code)
                continue
            if isinstance(page, BaseException):
                raise page
            value = page.content
            if value.version_id == hit.version_id and value.record_id == hit.record_id:
                data = value.model_dump(mode="json")
                # A compact result advertises a versioned page. The original and
                # its sources can then be read by the exact artifact identity.
                data["markdown"] = page.markdown[:12000]
                data.pop("edited_markdown", None)
                data["sections"] = [
                    section
                    | {
                        "text": section["text"][:1500],
                        "sources": section["sources"][:8],
                        "source_count": len(section["sources"]),
                    }
                    for section in data["sections"][:12]
                ]
                records[hit.record_id] = data
        by_revision = defaultdict(list)
        for hit in hits:
            if hit.canonical_revision_id and hit.source_revision_id:
                by_revision[(hit.canonical_revision_id, hit.source_revision_id)].append(
                    hit.record_id
                )
        for (canonical, source), ids in by_revision.items():
            try:
                page = await self.evidence.authority.document_artifacts(
                    snapshot.id,
                    DocumentArtifactsRequest(
                        correlation=self.evidence.correlation,
                        canonical_revision_id=canonical,
                        source_revision_id=source,
                        kind=kind,
                        limit=min(100, len(ids)),
                        record_ids=ids,
                    ),
                )
            except KnowledgeSearchClientError as error:
                if error.code != "artifact_unavailable":
                    raise
                failures.append(error.code)
                continue
            for entry in page.items:
                records[entry.record.id] = entry.record.model_dump(mode="json")
        return [records[hit.record_id] for hit in hits if hit.record_id in records]

    async def search(self, kind: str, request: ArtifactSearch):
        current = await self.evidence.snapshot()
        variant = "document" if kind == "page_index" else "library"
        hits, failures = await self._points(
            current,
            kind,
            request,
            variant=variant,
            dense=kind in ("navigation", "page_index"),
        )
        return {
            "items": await self._resolve(current, kind, hits, failures),
            "failures": list(dict.fromkeys(failures)),
        }

    async def graph(self, request: ArtifactSearch):
        current = await self.evidence.snapshot()
        nodes, failures = await self._points(
            current,
            "graph",
            request,
            variant="library",
            filters=(match("role", "entity"),),
            dense=True,
        )
        frontier = {item.record_id for item in nodes}
        visited = set(frontier)
        edges = {}
        for _ in range(2):
            if not frontier:
                break
            endpoints = q.Filter(
                should=[any_id("from_id", frontier), any_id("to_id", frontier)]
            )
            step = ArtifactSearch(target=request.target, limit=request.limit)
            filters = [match("role", "relation"), endpoints]
            if edges:
                filters.append(q.Filter(must_not=[any_id("record_id", edges)]))
            rows, errors = await self._points(
                current,
                "graph",
                step,
                variant="library",
                filters=tuple(filters),
            )
            failures.extend(errors)
            edges.update({row.record_id: row for row in rows})
            adjacent = {
                endpoint
                for row in rows
                for endpoint in (row.from_id, row.to_id)
                if endpoint
            }
            frontier = adjacent - visited
            visited.update(frontier)
        if adjacent_ids := visited - {item.record_id for item in nodes}:
            reached, errors = await self._points(
                current,
                "graph",
                ArtifactSearch(target=request.target, limit=20),
                variant="library",
                filters=(match("role", "entity"), any_id("record_id", adjacent_ids)),
            )
            nodes.extend(reached)
            failures.extend(errors)
        return {
            "entities": await self._resolve(current, "graph", nodes, failures),
            "relations": await self._resolve(
                current, "graph", list(edges.values()), failures
            ),
            "failures": list(dict.fromkeys(failures)),
        }

    async def claims(self, request: ArtifactSearch):
        current = await self.evidence.snapshot()
        if not request.query:
            return {"items": [], "verified_quotes": []}
        (body,) = await self.engine.search(
            current,
            SearchInput(queries=(request.query,), target=request.target),
            "hybrid",
        )
        anchored = []
        failures = [item.code for item in body.failures]
        if body.hits:
            anchored, errors = await self._points(
                current,
                "claims",
                ArtifactSearch(target=request.target, limit=request.limit),
                variant="document",
                filters=(
                    any_id("source_chunk_ids", {hit.chunk_id for hit in body.hits}),
                ),
            )
            failures.extend(errors)
        candidates, errors = await self._points(
            current, "claims", request, variant="document", dense=True
        )
        failures.extend(errors)
        unique = {item.record_id: item for item in anchored}
        for item in candidates:
            unique.setdefault(item.record_id, item)
        selected = list(unique.values())[: request.limit]
        items = await self._resolve(current, "claims", selected, failures)

        targets = tuple(
            self.evidence.quote_target(CompilationSource.model_validate(source))
            for item in items
            if item.get("verified")
            for source in item.get("sources", [])
            if source.get("quote")
        )[:8]
        quotes = (
            await self.evidence.read(EvidenceRead(targets=targets), fallback=False)
            if targets
            else None
        )
        return {
            "items": items,
            "verified_quotes": quotes,
            "failures": list(dict.fromkeys(failures)),
        }
