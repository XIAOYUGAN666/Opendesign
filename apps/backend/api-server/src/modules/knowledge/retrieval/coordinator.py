from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.composition import (
    MultimodalEmbeddingPort,
    SparseEmbeddingPort,
    TextEmbeddingPort,
)
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.integrations.qdrant import (
    KnowledgeVectorSearch,
    QdrantIntegrationError,
    QdrantKnowledgeStore,
)
from src.modules.knowledge.retrieval.contracts import (
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    RetrievalDiagnostics,
    SelectedScope,
)
from src.modules.knowledge.retrieval.evidence import hydrate_visual_parts, project_candidates
from src.modules.knowledge.retrieval.observability import RetrievalObserver
from src.modules.knowledge.retrieval.profile import KnowledgeRetrievalProfileV1
from src.modules.knowledge.retrieval.query_embeddings import create_query_embeddings
from src.modules.knowledge.retrieval.snapshot import freeze_snapshot, revalidate_snapshot


@dataclass(frozen=True, slots=True)
class KnowledgeRetrievalCoordinator:
    session_factory: Any
    text_embeddings: TextEmbeddingPort
    sparse_embeddings: SparseEmbeddingPort
    multimodal_embeddings: MultimodalEmbeddingPort
    vector_store: QdrantKnowledgeStore
    artifact_store: ArtifactStore
    profile: KnowledgeRetrievalProfileV1 = field(default_factory=KnowledgeRetrievalProfileV1)
    observer: RetrievalObserver = field(default_factory=RetrievalObserver)

    async def search(self, request: KnowledgeSearchRequest) -> KnowledgeSearchResponse:
        with self.observer.stage("request"):
            return await self._search(request)

    async def _search(self, request: KnowledgeSearchRequest) -> KnowledgeSearchResponse:
        deadline = time.monotonic() + self.profile.request_timeout_seconds
        try:
            async with asyncio.timeout(self.profile.request_timeout_seconds):
                for attempt in (1, 2):
                    with self.observer.stage("snapshot"):
                        snapshot = await freeze_snapshot(self.session_factory, request.scope)
                    if (
                        request.expected_snapshot_id is not None
                        and snapshot.snapshot_id != request.expected_snapshot_id
                    ):
                        raise KnowledgeSearchFailure("snapshot_unstable")
                    if not snapshot.knowledge_base_ids or not snapshot.version_ids:
                        if (
                            isinstance(request.scope, SelectedScope)
                            and not request.scope.knowledge_base_ids
                        ):
                            stable = True
                        else:
                            with self.observer.stage("revalidation"):
                                stable = await revalidate_snapshot(self.session_factory, snapshot)
                        if stable:
                            return KnowledgeSearchResponse(
                                status="no_evidence",
                                snapshot_id=snapshot.snapshot_id,
                                resolved_knowledge_base_ids=snapshot.knowledge_base_ids,
                                evidence=(),
                                visual_parts=(),
                                limitations=(),
                                diagnostics=RetrievalDiagnostics(
                                    candidate_count=0,
                                    returned_count=0,
                                    snapshot_attempt_count=attempt,
                                ),
                            )
                    else:
                        with self.observer.stage("embedding", count=lambda: 3):
                            embeddings = await create_query_embeddings(
                                self.text_embeddings,
                                self.sparse_embeddings,
                                self.multimodal_embeddings,
                                request.query,
                                timeout_seconds=max(0.001, deadline - time.monotonic()),
                            )
                        try:
                            qdrant_count = [0]

                            def observed_qdrant_count(counts: list[int] = qdrant_count) -> int:
                                return counts[0]

                            with self.observer.stage("qdrant", count=observed_qdrant_count):
                                await self.vector_store.verify_search_schema()
                                candidates = await self.vector_store.search(
                                    KnowledgeVectorSearch(
                                        knowledge_base_ids=snapshot.knowledge_base_ids,
                                        version_ids=snapshot.version_ids,
                                        embeddings=embeddings,
                                        branch_limit=self.profile.branch_candidate_limit,
                                        final_limit=self.profile.final_candidate_limit,
                                    )
                                )
                                qdrant_count[0] = len(candidates)
                        except QdrantIntegrationError as error:
                            code = (
                                "qdrant_unavailable"
                                if error.category == KnowledgeErrorCategory.QDRANT_UNAVAILABLE
                                else "qdrant_schema_mismatch"
                            )
                            raise KnowledgeSearchFailure(code) from None
                        try:
                            hydrated_count = [0]

                            def observed_hydrated_count(counts: list[int] = hydrated_count) -> int:
                                return counts[0]

                            with self.observer.stage("hydration", count=observed_hydrated_count):
                                projected = project_candidates(snapshot, candidates, self.profile)
                                hydrated, limitations = await hydrate_visual_parts(
                                    snapshot,
                                    candidates,
                                    projected,
                                    self.artifact_store,
                                    self.profile,
                                )
                                hydrated_count[0] = len(hydrated)
                        except ValueError:
                            raise KnowledgeSearchFailure("qdrant_schema_mismatch") from None
                        with self.observer.stage("revalidation"):
                            stable = await revalidate_snapshot(self.session_factory, snapshot)
                        if stable:
                            safe_evidence = tuple(item.safe for item in hydrated)
                            return KnowledgeSearchResponse(
                                status=(
                                    "partial"
                                    if limitations and safe_evidence
                                    else "success"
                                    if safe_evidence
                                    else "no_evidence"
                                ),
                                snapshot_id=snapshot.snapshot_id,
                                resolved_knowledge_base_ids=snapshot.knowledge_base_ids,
                                evidence=safe_evidence,
                                visual_parts=tuple(
                                    item.visual for item in hydrated if item.visual is not None
                                ),
                                limitations=limitations,
                                diagnostics=RetrievalDiagnostics(
                                    candidate_count=len(candidates),
                                    returned_count=len(safe_evidence),
                                    snapshot_attempt_count=attempt,
                                ),
                            )
                    if request.expected_snapshot_id is not None or attempt == 2:
                        raise KnowledgeSearchFailure("snapshot_unstable")
                raise KnowledgeSearchFailure("snapshot_unstable")
        except TimeoutError:
            raise KnowledgeSearchFailure("request_timeout") from None
