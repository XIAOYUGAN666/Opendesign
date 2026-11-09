import asyncio
import json
import os
from contextlib import AsyncExitStack
from dataclasses import asdict, replace
from functools import lru_cache
from pathlib import Path
from secrets import token_hex
from statistics import mean
from time import perf_counter
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, select

from src.infrastructure.app_factory import (
    _default_knowledge_integrations,
    configure_windows_asyncio_policy,
)
from src.infrastructure.auth.principals import Principal
from src.infrastructure.config.settings import Settings
from src.infrastructure.database.session import create_session_factory
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.composition import ProviderObservation
from src.modules.knowledge.enums import DocumentState
from src.modules.knowledge.integrations.qdrant import QdrantKnowledgeStore, RecallPoint
from src.modules.knowledge.models import KnowledgeDocument, KnowledgeResearchLease, SourceRevision
from src.modules.knowledge.reading import KnowledgeReader, evidence_kind, matches_body_location
from src.modules.knowledge.research import ResearchService
from src.modules.knowledge.retrieval.contracts import (
    SafeSearchCorrelation,
    SelectedScope,
    SheetLocation,
)
from src.modules.knowledge.retrieval.coordinator import (
    KnowledgeRetrievalCoordinator,
    _representation_bodies,
)
from src.modules.knowledge.retrieval.query_embeddings import query_vectors
from src.modules.knowledge.retrieval.ranking import Candidate, rank_candidates
from src.modules.knowledge.retrieval.read_contracts import (
    EvidenceReadTarget,
    ReadRequest,
    SearchQuery,
    SearchRequest,
)
from tests.evaluation.knowledge_retrieval.harness import (
    CONTEXT_BUDGETS,
    ContextAnchor,
    ContextObservation,
    evaluate_context,
    fuse_observed_recall,
    load_context_gold,
)


def test_context_requires_native_location_content_and_verified_handoff() -> None:
    location = SheetLocation(kind="sheet", sheet_name="Loads", cell_range="B2:D6")
    anchor = ContextAnchor(kind="table", location=location, terms=("kN", "Permanent"))
    key = UUID(int=1), UUID(int=2)
    row = ContextObservation(key, "table", location, "Permanent 10 kN", False)
    report = evaluate_context(
        (anchor,), candidates=(row,), reads=(row,), delivered=frozenset(), k=100
    )
    assert report.recall_at_k == report.exact_read_coverage == 1
    assert report.delivery_coverage == 0
    delivered = evaluate_context(
        (anchor,), candidates=(row,), reads=(row,), delivered=frozenset({key}), k=100
    )
    assert delivered.delivery_coverage == 1


def test_handbook_gold_uses_disjoint_chapter_groups() -> None:
    cases = load_context_gold().cases
    development = {case.group for case in cases if case.split == "development"}
    held_out = {case.group for case in cases if case.split == "held_out"}
    assert development and held_out and development.isdisjoint(held_out)
    assert any(anchor.visual_required for case in cases for anchor in case.anchors)
    assert any(not case.anchors for case in cases)


def test_fusion_uses_actual_scores_and_keeps_representation_keys() -> None:
    canonical = UUID(int=1)
    a, b, c = (
        RecallPoint(canonical, UUID(int=index), score)
        for index, score in ((2, 7.0), (3, 2.0), (4, 1.0))
    )
    lanes = ((a, b, c), (b, c))
    assert fuse_observed_recall(lanes, method="rrf", budget=2)[0] == b
    assert fuse_observed_recall(lanes, method="dbsf", budget=2)[0] == b
    assert fuse_observed_recall(((a,), (a,)), method="dbsf", budget=2) == (a,)


@pytest.mark.skipif(
    not os.getenv("KNOWLEDGE_EVAL_LIVE_DATA_ROOT"),
    reason="explicit live handbook evaluation required",
)
def test_live_handbook_candidate_and_rerank_ablations() -> None:
    """Use the published handbook, production ports, and fresh Beijing query embeddings."""
    configure_windows_asyncio_policy()
    asyncio.run(_evaluate_live_handbook())


async def _evaluate_live_handbook() -> None:
    gold = load_context_gold()
    root = Path(os.environ["KNOWLEDGE_EVAL_LIVE_DATA_ROOT"]).resolve(strict=True)
    assert root.name == "knowledge" and (root / "artifacts").is_dir()
    settings = Settings(api_server_agent_token=token_hex(32))
    sessions = create_session_factory(settings)
    store = ArtifactStore(root, max_source_bytes=settings.knowledge_max_source_bytes)
    research = ResearchService(sessions, store)
    principal = Principal("agent-internal")
    correlation = SafeSearchCorrelation(
        thread_id=str(uuid4()), run_id=str(uuid4()), task_tool_call_id="handbook-ablation"
    )
    async with AsyncExitStack() as stack:
        stack.push_async_callback(sessions.kw["bind"].dispose)
        async with sessions() as session:
            base_id, document_id = (
                await session.execute(
                    select(KnowledgeDocument.knowledge_base_id, KnowledgeDocument.id)
                    .join(SourceRevision, SourceRevision.document_id == KnowledgeDocument.id)
                    .where(
                        KnowledgeDocument.enabled,
                        KnowledgeDocument.state == DocumentState.ACTIVE,
                        SourceRevision.sha256 == gold.source_sha256,
                    )
                )
            ).one()
        context = await research.open(
            SelectedScope(kind="selected", knowledge_base_ids=(base_id,)),
            correlation,
            principal=principal,
        )

        async def release_evaluation_lease() -> None:
            async with sessions.begin() as session:
                await session.execute(
                    delete(KnowledgeResearchLease).where(KnowledgeResearchLease.id == context.id)
                )

        stack.push_async_callback(release_evaluation_lease)
        member = next(member for member in context.members if member.document_id == document_id)
        reader = KnowledgeReader(sessions, store, b"live-evaluation-local-only")
        document = await reader.load_document(member)
        assert document.manifest.source.sha256 == gold.source_sha256
        representations = await reader.load_representations(member, context)
        by_id = {unit.representation_id: unit for unit in representations.units}
        ports = _default_knowledge_integrations(settings, store, stack)
        qdrant = ports.vector_store
        assert isinstance(qdrant, QdrantKnowledgeStore) and ports.reranker and context.generation_id
        provider_usage: list[ProviderObservation] = []
        rerank_failures: dict[str, int] = {}

        class ObservedProvider:
            async def embed_text(self, *args, **kwargs):
                result = await ports.embeddings.embed_text(*args, **kwargs)
                provider_usage.extend(result.observations)
                return result

            async def embed_visual(self, *args, **kwargs):
                result = await ports.embeddings.embed_visual(*args, **kwargs)
                provider_usage.extend(result.observations)
                return result

            async def rerank(self, *args, **kwargs):
                assert ports.reranker is not None
                result = await ports.reranker.rerank(*args, **kwargs)
                if result.observation:
                    provider_usage.append(result.observation)
                for category in result.failures.values():
                    rerank_failures[category] = rerank_failures.get(category, 0) + 1
                return result

        provider = ObservedProvider()

        class ObservedCoordinator(KnowledgeRetrievalCoordinator):
            before_rerank: tuple[ContextObservation, ...] = ()

            async def _map_evidence(self, lanes, context, request):
                result = await super()._map_evidence(lanes, context, request)
                evidence, rankings, indices, _, _ = result
                candidates = tuple(
                    Candidate(*key, tuple(sorted(values))) for key, values in indices.items()
                )
                self.before_rerank = tuple(
                    ContextObservation(
                        candidate.identity,
                        evidence_kind(item.body),
                        item.body.location,
                        (item.body.block.text or " ".join(item.body.block.captions))[:2000],
                        item.visual is not None,
                    )
                    for candidate in rank_candidates(candidates, rankings, limit=request.limit)
                    for item in (evidence[candidate.identity],)
                )
                return result

        coordinator = ObservedCoordinator(sessions, qdrant, provider, provider, reader)
        await qdrant.verify_generation_for_recall(context.generation_id, representations.profile)

        async def guard() -> None:
            await research.load(context.id, correlation, principal=principal)

        selection = os.environ.get("KNOWLEDGE_EVAL_CASE")
        cases = tuple(case for case in gold.cases if selection is None or case.id == selection)
        assert cases
        fused_recalls: dict[str, list[float]] = {"all": []}
        for case in cases:
            provider_usage.clear()
            rerank_failures.clear()
            location = next(
                (
                    anchor.location
                    for anchor in case.anchors
                    if anchor.location.kind == "page"
                    and f"第{anchor.location.physical_page}页" in case.question
                ),
                None,
            )
            query = SearchQuery(text=case.question, document_id=document_id, location=location)
            request = SearchRequest(correlation=correlation, queries=(query,), limit=30)
            start = perf_counter()
            vectors = await query_vectors(provider, request, 0, representations.profile, None)
            lanes = {}
            needles = [
                ("lexical", case.question),
                *((item.branch, item.values) for item in vectors if item.values is not None),
            ]
            if location is not None:
                needles.append(("exact", ()))
            for branch, needle in needles:
                lanes[branch] = await qdrant.recall(
                    generation_id=context.generation_id,
                    profile_sha256=representations.profile.sha256,
                    base_id=base_id,
                    canonical_ids=(member.canonical_revision_id,),
                    branch=branch,
                    query=needle,
                    location=location,
                    limit=200,
                )

            @lru_cache(maxsize=1000)
            def project(point, active_query=query):
                unit = by_id[point.representation_id]
                return tuple(
                    ContextObservation(
                        (point.canonical_id, body.block.block_id),
                        evidence_kind(body),
                        body.location,
                        " ".join((body.block.text or "", *body.block.captions)),
                        unit.representation_kind in {"page_visual", "region_visual"},
                    )
                    for body in _representation_bodies(document, unit, active_query)
                )

            def observe(points, projection=project):
                observations = {}
                for point in points:
                    for observation in projection(point):
                        previous = observations.get(observation.identity)
                        if previous is None:
                            observations[observation.identity] = observation
                        elif observation.verified_visual and not previous.verified_visual:
                            observations[observation.identity] = replace(
                                previous, verified_visual=True
                            )
                return tuple(observations.values())

            variants = {}
            for budget in CONTEXT_BUDGETS:
                for name, points in lanes.items():
                    variants[f"{name}@{budget}"] = evaluate_context(
                        case.anchors,
                        candidates=observe(points[:budget]),
                        reads=(),
                        delivered=frozenset(),
                        k=budget,
                    ).recall_at_k
                for method in ("rrf", "dbsf"):
                    fused = fuse_observed_recall(
                        tuple(lanes.values()), method=method, budget=budget
                    )
                    variants[f"{method}@{budget}"] = evaluate_context(
                        case.anchors,
                        candidates=observe(fused),
                        reads=(),
                        delivered=frozenset(),
                        k=budget,
                    ).recall_at_k
            branch_elapsed_ms = round((perf_counter() - start) * 1000)
            start = perf_counter()
            response = await coordinator.search(request, context, image=None, guard=guard)
            production_elapsed_ms = round((perf_counter() - start) * 1000)
            start = perf_counter()
            ranked = tuple(
                ContextObservation(
                    (hit.locator.canonical_revision_id, hit.locator.block_id),
                    hit.kind,
                    hit.locator.location,
                    hit.excerpt,
                    bool(hit.visuals),
                )
                for hit in response.hits
            )
            all_read_targets = []
            for anchor in case.anchors:
                for body in document.bodies:
                    if evidence_kind(body) != anchor.kind or not matches_body_location(
                        anchor.location, body
                    ):
                        continue
                    observed = ContextObservation(
                        (member.canonical_revision_id, body.block.block_id),
                        anchor.kind,
                        body.location,
                        " ".join((body.block.text or "", *body.block.captions)),
                        True,
                    )
                    if observed.matches(anchor):
                        all_read_targets.append(
                            EvidenceReadTarget(kind="evidence", locator=document.locator(body))
                        )
            reads = []
            if all_read_targets:
                unique_targets = tuple(dict.fromkeys(all_read_targets))[:16]
                result_read = await reader.read(
                    ReadRequest(
                        correlation=correlation, targets=unique_targets, include_visual=True
                    ),
                    context,
                )
                for item in result_read.items:
                    received_visual = False
                    for ref in item.visuals[:3]:
                        if await reader.read_visual(ref, context):
                            received_visual = True
                            break
                    reads.extend(
                        ContextObservation(
                            (block.locator.canonical_revision_id, block.locator.block_id),
                            block.kind,
                            block.locator.location,
                            " ".join((block.text, *block.captions)),
                            received_visual,
                        )
                        for block in item.blocks
                    )
            result = evaluate_context(
                case.anchors, candidates=ranked, reads=tuple(reads), delivered=frozenset(), k=30
            )
            before_rerank = evaluate_context(
                case.anchors,
                candidates=coordinator.before_rerank,
                reads=(),
                delivered=frozenset(),
                k=30,
            )
            adjacency = None
            if len(case.anchors) > 1 and response.hits:
                direct = await reader.read(
                    ReadRequest(
                        correlation=correlation,
                        targets=(
                            EvidenceReadTarget(kind="evidence", locator=response.hits[0].locator),
                        ),
                        include_relations=True,
                    ),
                    context,
                )
                neighbors = tuple(
                    dict.fromkeys(
                        locator
                        for item in direct.items
                        for block in item.blocks
                        for locator in block.relations
                    )
                )[:12]
                expanded = (
                    await reader.read(
                        ReadRequest(
                            correlation=correlation,
                            targets=tuple(
                                EvidenceReadTarget(kind="evidence", locator=locator)
                                for locator in neighbors
                            ),
                        ),
                        context,
                    )
                    if neighbors
                    else None
                )
                adjacent = tuple(
                    ContextObservation(
                        (block.locator.canonical_revision_id, block.locator.block_id),
                        block.kind,
                        block.locator.location,
                        " ".join((block.text, *block.captions)),
                        False,
                    )
                    for item in (expanded.items if expanded else ())
                    for block in item.blocks
                )
                adjacency = {
                    "neighbor_count": len(adjacent),
                    "without_expansion": evaluate_context(
                        case.anchors, candidates=ranked[:1], reads=(), delivered=frozenset(), k=1
                    ).recall_at_k,
                    "with_expansion": evaluate_context(
                        case.anchors,
                        candidates=(*ranked[:1], *adjacent),
                        reads=(),
                        delivered=frozenset(),
                        k=1 + len(adjacent),
                    ).recall_at_k,
                }
            print(
                json.dumps(
                    {
                        "case": case.id,
                        "split": case.split,
                        "format": case.format_family,
                        "candidate_recall": variants,
                        "before_rerank": {
                            key: value
                            for key, value in asdict(before_rerank).items()
                            if key in {"recall_at_k", "mrr", "ndcg_at_k"}
                        },
                        "adjacency": adjacency,
                        "production_ranking": {
                            key: value
                            for key, value in asdict(result).items()
                            if key in {"recall_at_k", "mrr", "ndcg_at_k"}
                        },
                        "live_query_and_candidate_ms": branch_elapsed_ms,
                        "production_search_ms": production_elapsed_ms,
                        "exact_read_ms": round((perf_counter() - start) * 1000),
                        "exact_read_coverage": result.exact_read_coverage,
                        "branch_issues": [issue.model_dump() for issue in response.branch_issues],
                        "query_embedding_issues": {
                            item.branch: item.failure for item in vectors if item.failure
                        },
                        "rerank_failures": rerank_failures,
                        "provider_observations": [
                            asdict(observation) for observation in provider_usage
                        ],
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
            assert all(
                hit.document_id == document_id
                and hit.locator.canonical_revision_id == member.canonical_revision_id
                for hit in response.hits
            )
            if case.anchors:
                assert result.exact_read_coverage == 1, case.id
                recall = variants["rrf@100"]
                assert recall is not None
                fused_recalls["all"].append(recall)
                for kind in {anchor.kind for anchor in case.anchors}:
                    subset = tuple(anchor for anchor in case.anchors if anchor.kind == kind)
                    modality = evaluate_context(
                        subset,
                        candidates=observe(
                            fuse_observed_recall(tuple(lanes.values()), method="rrf", budget=100)
                        ),
                        reads=(),
                        delivered=frozenset(),
                        k=100,
                    ).recall_at_k
                    assert modality is not None
                    fused_recalls.setdefault(kind, []).append(modality)
        if fused_recalls["all"]:
            assert mean(fused_recalls["all"]) >= 0.95, fused_recalls
            assert all(
                mean(scores) >= 0.90 for group, scores in fused_recalls.items() if group != "all"
            ), fused_recalls
