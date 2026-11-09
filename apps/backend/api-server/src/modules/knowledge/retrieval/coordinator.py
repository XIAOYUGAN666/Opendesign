"""Scope Qdrant recall, map representations to verified evidence, and rerank."""

from __future__ import annotations

import asyncio
import logging
import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.manifest import GenerationManifest
from src.modules.knowledge.artifacts.store import ArtifactStoreError
from src.modules.knowledge.composition import (
    EmbeddingInput,
    EmbeddingPort,
    RequestGuard,
    RerankPort,
)
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.integrations.qdrant import (
    QdrantIntegrationError,
    QdrantKnowledgeStore,
    RecallBranch,
    RecallPoint,
)
from src.modules.knowledge.models import IndexGeneration, KnowledgeDocument
from src.modules.knowledge.provider_policy import BEIJING_PROFILE
from src.modules.knowledge.reading import (
    DocumentEvidence,
    KnowledgeReader,
    evidence_kind,
    matches_body_location,
)
from src.modules.knowledge.representation.types import (
    CanonicalBody,
    RepresentationManifest,
    RepresentationUnit,
)
from src.modules.knowledge.research import ResearchContext, ResearchMember
from src.modules.knowledge.retrieval.profile import (
    TEXT_EMBEDDING_FRAMING_RESERVE,
    RepresentationProfile,
    text_payload_nfd_bytes,
)
from src.modules.knowledge.retrieval.query_embeddings import query_vectors
from src.modules.knowledge.retrieval.ranking import (
    Candidate,
    EvidenceIdentity,
    RankingLane,
    rank_candidates,
)
from src.modules.knowledge.retrieval.read_contracts import (
    SearchBranchIssue,
    SearchHit,
    SearchQuery,
    SearchRequest,
    SearchResult,
    VisualEvidenceReference,
)

_RECALL_LIMIT = 50
_REPRESENTATION_LIMIT = 100
_RERANK_LIMIT = 50
_RERANK_VISUAL_BYTES = 24 * 1024 * 1024
_VISUAL_SPECIFICITY = {"region_visual": 2, "page_visual": 1}
logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class _Lane:
    query_index: int
    branch: RecallBranch
    points: tuple[RecallPoint, ...]


@dataclass(frozen=True, slots=True)
class _Evidence:
    document: DocumentEvidence
    body: CanonicalBody
    representative: RepresentationUnit

    @property
    def visual(self) -> VisualEvidenceReference | None:
        unit = self.representative
        if unit.representation_kind not in {"page_visual", "region_visual"}:
            return None
        asset = unit.content_reference
        return VisualEvidenceReference(
            canonical_revision_id=asset.version_id,
            representation_id=unit.representation_id,
            location=unit.location,
            mime_type="image/png",
            sha256=asset.sha256,
            size_bytes=asset.size_bytes,
        )


class KnowledgeRetrievalCoordinator:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        store: QdrantKnowledgeStore,
        embeddings: EmbeddingPort,
        reranker: RerankPort,
        reader: KnowledgeReader,
    ) -> None:
        self._sessions = sessions
        self._store = store
        self._embeddings = embeddings
        self._reranker = reranker
        self._reader = reader
        self._slots = asyncio.Semaphore(8)

    async def _profile(self, context: ResearchContext) -> RepresentationProfile:
        async with self._sessions() as session:
            row = await session.get(IndexGeneration, context.generation_id)
            if row is None or row.manifest_sha256 != context.generation_sha256:
                raise KnowledgeSearchFailure("research_context_stale")
            try:
                manifest = GenerationManifest.model_validate(row.manifest_json)
                if manifest.sha256 != context.generation_sha256:
                    raise ValueError("generation hash mismatch")
                return manifest.profile
            except ValueError:
                raise KnowledgeSearchFailure("artifact_unavailable") from None

    async def _recall(
        self,
        context: ResearchContext,
        request: SearchRequest,
        profile: RepresentationProfile,
        query_index: int,
        image: tuple[str, bytes] | None,
    ) -> tuple[list[_Lane], list[SearchBranchIssue]]:
        assert context.generation_id is not None
        generation_id = context.generation_id
        query = request.queries[query_index]
        scoped: dict[UUID, list[UUID]] = defaultdict(list)
        for member in context.members:
            if query.document_id is None or member.document_id == query.document_id:
                scoped[member.knowledge_base_id].append(member.canonical_revision_id)
        if not scoped:
            return [], []
        failures: list[SearchBranchIssue] = []
        lanes: list[_Lane] = []

        async def fetch(
            branch: RecallBranch, needle: str | tuple[float, ...] | tuple[str, ...]
        ) -> None:
            async def one(base: UUID, members: list[UUID]) -> _Lane | None:
                try:
                    async with self._slots, asyncio.timeout(10):
                        points = await self._store.recall(
                            generation_id=generation_id,
                            profile_sha256=profile.sha256,
                            base_id=base,
                            canonical_ids=tuple(members),
                            branch=branch,
                            query=needle,
                            location=query.location,
                            limit=_RECALL_LIMIT,
                        )
                    return _Lane(query_index, branch, points)
                except TimeoutError:
                    failures.append(
                        SearchBranchIssue(query_index=query_index, branch=branch, code="timeout")
                    )
                except Exception:  # noqa: BLE001 -- transport errors may contain payload.
                    failures.append(
                        SearchBranchIssue(
                            query_index=query_index, branch=branch, code="unavailable"
                        )
                    )
                return None

            lanes.extend(
                lane
                for lane in await asyncio.gather(*(one(base, ids) for base, ids in scoped.items()))
                if lane is not None
            )

        async def dense() -> None:
            vectors = await query_vectors(self._embeddings, request, query_index, profile, image)
            for vector in vectors:
                if vector.failure:
                    failures.append(
                        SearchBranchIssue(
                            query_index=query_index,
                            branch=vector.branch,
                            code=vector.failure,
                        )
                    )
            await asyncio.gather(
                *(
                    fetch(vector.branch, vector.values)
                    for vector in vectors
                    if vector.values is not None
                )
            )

        work = [dense()]
        if query.text:
            work.append(fetch("lexical", query.text))
        if (
            query.exact_terms
            or (
                query.location is not None
                and query.location.kind in {"page", "slide", "sheet", "document"}
            )
            or (
                query.location is not None
                and query.location.kind == "web"
                and query.location.fragment
            )
        ):
            work.append(fetch("exact", query.exact_terms))
        if len(work) == 1 and not query.text and image is None:
            failures.append(
                SearchBranchIssue(query_index=query_index, branch="exact", code="unsupported")
            )
        await asyncio.gather(*work)
        return lanes, failures

    async def _map_evidence(
        self,
        lanes: tuple[_Lane, ...],
        context: ResearchContext,
        request: SearchRequest,
    ) -> tuple[
        dict[EvidenceIdentity, _Evidence],
        tuple[RankingLane, ...],
        dict[EvidenceIdentity, set[int]],
        dict[EvidenceIdentity, set[RecallBranch]],
        bool,
    ]:
        representation_queries: dict[EvidenceIdentity, set[int]] = defaultdict(set)
        for lane in lanes:
            for point in lane.points:
                representation_queries[(point.canonical_id, point.representation_id)].add(
                    lane.query_index
                )
        shortlisted = rank_candidates(
            tuple(
                Candidate(*key, tuple(sorted(indices)))
                for key, indices in representation_queries.items()
            ),
            tuple(
                RankingLane(
                    tuple((point.canonical_id, point.representation_id) for point in lane.points)
                )
                for lane in lanes
            ),
            limit=_REPRESENTATION_LIMIT,
        )
        selected = {candidate.identity for candidate in shortlisted}
        members: dict[UUID, ResearchMember] = {
            member.canonical_revision_id: member for member in context.members
        }
        documents: dict[UUID, DocumentEvidence] = {}
        manifests: dict[UUID, RepresentationManifest] = {}
        resolved: dict[tuple[int, EvidenceIdentity], tuple[EvidenceIdentity, ...]] = {}
        evidence: dict[EvidenceIdentity, _Evidence] = {}
        query_indices: dict[EvidenceIdentity, set[int]] = defaultdict(set)
        branches: dict[EvidenceIdentity, set[RecallBranch]] = defaultdict(set)
        incomplete = False
        rankings = []
        for lane in lanes:
            lane_keys: list[EvidenceIdentity] = []
            secondary_keys: list[EvidenceIdentity] = []
            for point in lane.points:
                key = point.canonical_id, point.representation_id
                if key not in selected:
                    continue
                query_key = lane.query_index, key
                if query_key not in resolved:
                    try:
                        if point.canonical_id not in documents:
                            member = members[point.canonical_id]
                            documents[point.canonical_id] = await self._reader.load_document(member)
                            manifests[point.canonical_id] = await self._reader.load_representations(
                                member, context
                            )
                        document = documents[point.canonical_id]
                        unit = next(
                            (
                                unit
                                for unit in manifests[point.canonical_id].units
                                if unit.representation_id == point.representation_id
                            ),
                            None,
                        )
                        if unit is None:
                            raise ValueError("unowned recall point")
                        bodies = _representation_bodies(
                            document, unit, request.queries[lane.query_index]
                        )
                        mapped_ids = []
                        for body in bodies:
                            identity = point.canonical_id, body.block.block_id
                            mapped_ids.append(identity)
                            previous = evidence.get(identity)
                            if previous is None or _VISUAL_SPECIFICITY.get(
                                unit.representation_kind, 0
                            ) > _VISUAL_SPECIFICITY.get(
                                previous.representative.representation_kind, 0
                            ):
                                evidence[identity] = _Evidence(document, body, unit)
                        resolved[query_key] = tuple(mapped_ids)
                    except (ArtifactStoreError, OSError, KeyError, ValueError):
                        incomplete = True
                        continue
                identities = resolved[query_key]
                for identity in identities:
                    query_indices[identity].add(lane.query_index)
                    branches[identity].add(lane.branch)
                lane_keys.extend(identities[:1])
                secondary_keys.extend(identities[1:])
            rankings.append(
                RankingLane(tuple(lane_keys), weight=2 if lane.branch == "exact" else 1)
            )
            if secondary_keys:
                primary_keys = set(lane_keys)
                rankings.append(
                    RankingLane(
                        tuple(key for key in secondary_keys if key not in primary_keys), weight=0.5
                    )
                )
        return evidence, tuple(rankings), query_indices, branches, incomplete

    async def _rerank(
        self,
        selected: tuple[Candidate, ...],
        evidence: dict[EvidenceIdentity, _Evidence],
        request: SearchRequest,
        image: tuple[str, bytes] | None,
        guard: RequestGuard,
    ) -> tuple[list[RankingLane], list[SearchBranchIssue]]:
        lanes = []
        failures = []
        for index, query in enumerate(request.queries):
            for visual in (False, True):
                branch: Literal["visual_rerank", "text_rerank"] = (
                    "visual_rerank" if visual else "text_rerank"
                )
                if not query.text and (not visual or image is None):
                    continue
                by_id: dict[str, EvidenceIdentity] = {}
                inputs = []
                visual_bytes = 0
                for candidate in selected:
                    if index not in candidate.query_indices:
                        continue
                    item = evidence[candidate.identity]
                    ref = item.visual
                    if visual and ref is None:
                        continue
                    key = f"{candidate.canonical_id.hex}-{candidate.block_id.hex}"
                    if visual and ref is not None:
                        try:
                            if visual_bytes + ref.size_bytes > _RERANK_VISUAL_BYTES:
                                raise ValueError("visual budget exceeded")
                            data = await asyncio.to_thread(
                                self._reader.read_verified_png,
                                item.representative.content_reference,
                            )
                            visual_bytes += len(data)
                        except (ArtifactStoreError, OSError, ValueError):
                            failures.append(
                                SearchBranchIssue(
                                    query_index=index, branch=branch, code="incomplete"
                                )
                            )
                            continue
                        value = EmbeddingInput(id=key, image=data, mime_type=ref.mime_type)
                    else:
                        text = item.body.block.text or " ".join(item.body.block.captions)
                        if not text:
                            continue
                        value = EmbeddingInput(id=key, text=_rerank_excerpt(text, query))
                    by_id[key] = candidate.identity
                    inputs.append(value)
                if not inputs:
                    continue
                await guard()
                try:
                    async with asyncio.timeout(25):
                        result = await self._reranker.rerank(
                            EmbeddingInput(
                                id=f"query-{index}",
                                text=query.text or None,
                                image=image[1] if visual and image else None,
                                mime_type=image[0] if visual and image else None,
                            ),
                            tuple(inputs),
                            visual=visual,
                            guard=guard,
                        )
                except TimeoutError:
                    failures.append(
                        SearchBranchIssue(query_index=index, branch=branch, code="timeout")
                    )
                    continue
                except KnowledgeSearchFailure:
                    raise
                except Exception:  # noqa: BLE001 -- provider error may contain source text or images.
                    failures.append(
                        SearchBranchIssue(query_index=index, branch=branch, code="unavailable")
                    )
                    continue
                if set(by_id) != set(result.scores) or result.failures:
                    failures.append(
                        SearchBranchIssue(query_index=index, branch=branch, code="incomplete")
                    )
                ranked = sorted(
                    (key for key in result.scores if key in by_id),
                    key=lambda key: (-result.scores[key], key),
                )
                lanes.append(RankingLane(tuple(by_id[key] for key in ranked), weight=2))
        return lanes, failures

    async def search(
        self,
        request: SearchRequest,
        context: ResearchContext,
        *,
        image: tuple[str, bytes] | None,
        guard: RequestGuard,
    ) -> SearchResult:
        if context.generation_id is None or not context.members:
            return SearchResult(status="no_evidence", hits=())
        profile = await self._profile(context)
        try:
            async with asyncio.timeout(8):
                await self._store.verify_generation_for_recall(context.generation_id, profile)
        except TimeoutError:
            raise KnowledgeSearchFailure("request_timeout") from None
        except QdrantIntegrationError as error:
            code = (
                "qdrant_schema_mismatch"
                if error.category == KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH
                else "qdrant_unavailable"
            )
            raise KnowledgeSearchFailure(code) from None
        results = await asyncio.gather(
            *(
                self._recall(context, request, profile, index, image)
                for index in range(len(request.queries))
            )
        )
        lanes = tuple(lane for result, _ in results for lane in result)
        failures = [failure for _, result in results for failure in result]
        evidence, rankings, indices, branches, incomplete = await self._map_evidence(
            lanes, context, request
        )
        candidates = tuple(
            Candidate(*key, tuple(sorted(query_indices))) for key, query_indices in indices.items()
        )
        preliminary = rank_candidates(candidates, rankings, limit=_RERANK_LIMIT)
        rerank_timed_out = False
        try:
            async with asyncio.timeout(12):
                reranked, issues = await self._rerank(preliminary, evidence, request, image, guard)
            failures.extend(issues)
        except TimeoutError:
            reranked = []
            rerank_timed_out = True
        final = rank_candidates(candidates, (*rankings, *reranked), limit=request.limit)
        documents = {
            evidence[candidate.identity].document.manifest.source.document_id for candidate in final
        }
        async with self._sessions() as session:
            names = {
                key: name
                for key, name in (
                    await session.execute(
                        select(KnowledgeDocument.id, KnowledgeDocument.display_name).where(
                            KnowledgeDocument.id.in_(documents)
                        )
                    )
                ).all()
            }
        hits = []
        for candidate in final:
            item = evidence[candidate.identity]
            source = item.document.manifest.source
            if source.document_id not in names:
                incomplete = True
                continue
            ref = item.visual
            hits.append(
                SearchHit(
                    locator=item.document.locator(item.body),
                    knowledge_base_id=source.knowledge_base_id,
                    document_id=source.document_id,
                    document_name=names[source.document_id],
                    kind=evidence_kind(item.body),
                    excerpt=(item.body.block.text or " ".join(item.body.block.captions))[:2000],
                    branches=tuple(sorted(branches[candidate.identity])),
                    query_indices=candidate.query_indices,
                    visuals=(ref,) if ref is not None else (),
                )
            )
        gaps = []
        if incomplete:
            gaps.append("evidence_unavailable")
        if rerank_timed_out:
            gaps.append("rerank_budget_exhausted")
        covered = {index for hit in hits for index in hit.query_indices}
        if len(request.queries) > 1 and len(covered) != len(request.queries):
            gaps.append("subquestion_uncovered")
        deduplicated = {(failure.query_index, failure.branch): failure for failure in failures}
        logger.info(
            "knowledge retrieval completed query_count=%d lane_count=%d hit_count=%d issue_count=%d",
            len(request.queries),
            len(lanes),
            len(hits),
            len(deduplicated),
        )
        return SearchResult(
            status="partial" if gaps or failures else "ok" if hits else "no_evidence",
            hits=tuple(hits),
            gaps=tuple(gaps),
            branch_issues=tuple(deduplicated.values()),
        )


def _query_fragments(text: str) -> tuple[str, ...]:
    words = re.findall(r"[a-z0-9_]+|[\u3400-\u9fff]+", text.casefold())
    return tuple(
        fragment
        for word in words
        for fragment in (
            tuple(word[index : index + 2] for index in range(len(word) - 1))
            if len(word) > 2 and "\u3400" <= word[0] <= "\u9fff"
            else (word,)
        )
    )


def _rerank_excerpt(text: str, query: SearchQuery) -> str:
    """Select a ranking input while the complete canonical body remains available."""
    budget = BEIJING_PROFILE.rerank_token_limit - TEXT_EMBEDDING_FRAMING_RESERVE
    if text_payload_nfd_bytes(text) <= budget:
        return text
    terms = (*map(str.casefold, query.exact_terms), *_query_fragments(query.text))
    window_chars = budget // 4

    def score(excerpt: str) -> int:
        folded = excerpt.casefold()
        return sum(term in folded for term in terms)

    ranked = max(
        (text[start : start + window_chars] for start in range(0, len(text), window_chars // 2)),
        key=score,
    )
    while text_payload_nfd_bytes(ranked) > budget:
        ranked = ranked[: len(ranked) * 3 // 4]
    return ranked


def _representation_bodies(
    document: DocumentEvidence, unit: RepresentationUnit, query: SearchQuery
) -> tuple[CanonicalBody, ...]:
    candidates = [
        body
        for body in document.bodies
        if body.block.block_id in unit.canonical_block_ids
        and (not query.kinds or evidence_kind(body) in query.kinds)
        and (query.location is None or matches_body_location(query.location, body))
    ]
    terms = tuple(term.casefold() for term in query.exact_terms)
    fragments = _query_fragments(query.text)

    def relevance(body: CanonicalBody) -> tuple[int, int, int]:
        haystack = " ".join((body.block.text or "", *body.block.captions)).casefold()
        return (
            4 * sum(term in haystack for term in terms)
            + sum(fragment in haystack for fragment in fragments),
            int(
                unit.representation_kind in {"page_visual", "region_visual"}
                and evidence_kind(body) in {"image", "chart", "formula", "table"}
            ),
            -body.block.reading_order,
        )

    ranked = sorted(
        ((relevance(body), body) for body in candidates), key=lambda pair: pair[0], reverse=True
    )
    primary = tuple(body for _, body in ranked[:1])
    if unit.representation_kind != "text":
        return primary
    return (*primary, *(body for score, body in ranked[1:3] if score[0] > 0))
