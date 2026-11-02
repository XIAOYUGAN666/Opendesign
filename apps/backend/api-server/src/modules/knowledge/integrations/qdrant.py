from __future__ import annotations

import asyncio
import json
import math
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from qdrant_client import models

from src.modules.knowledge.enums import KnowledgeErrorCategory, PointKind, SourceKind
from src.modules.knowledge.provider_policy import QDRANT_WRITE_POLICY
from src.modules.knowledge.retrieval.query_embeddings import QueryEmbeddingBundle

_VECTOR_NAMES = frozenset({"text_dense", "text_sparse", "multimodal_dense"})
_FORBIDDEN_RAW_KEY = re.compile(
    r"(?:api[_-]?key|authorization|credential|password|request[_-]?body|secret|token|vector|embedding)",
    re.IGNORECASE,
)
_ABSOLUTE_WINDOWS_PATH = re.compile(r"^[a-zA-Z]:[\\/]")
_RETRIEVAL_PAYLOAD_FIELDS = (
    "knowledge_base_id",
    "document_id",
    "version_id",
    "point_kind",
    "page_index",
    "page_range",
    "content",
    "asset_refs",
    "asset_sha256",
)


class QdrantIntegrationError(RuntimeError):
    def __init__(self, category: KnowledgeErrorCategory) -> None:
        self.category = category
        super().__init__(category.value)


class KnowledgeVectorSearch(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    knowledge_base_ids: tuple[UUID, ...]
    version_ids: tuple[UUID, ...]
    embeddings: QueryEmbeddingBundle = Field(repr=False)
    branch_limit: int = Field(ge=2, le=100)
    final_limit: int = Field(ge=1, le=30)
    # Internal evaluation-only ablation input. Product requests cannot set it;
    # the coordinator always uses the default all-three RRF profile.
    branch_names: tuple[Literal["text_dense", "text_sparse", "multimodal_dense"], ...] = (
        "text_dense",
        "text_sparse",
        "multimodal_dense",
    )

    @field_validator("branch_names")
    @classmethod
    def fixed_ablation_grid(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        allowed = {
            ("text_dense",),
            ("text_sparse",),
            ("multimodal_dense",),
            ("text_dense", "text_sparse"),
            ("text_dense", "text_sparse", "multimodal_dense"),
        }
        if value not in allowed:
            raise ValueError("unsupported internal retrieval ablation")
        return value


class KnowledgeCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    point_id: UUID
    knowledge_base_id: UUID
    document_id: UUID
    version_id: UUID
    point_kind: PointKind
    page_index: int | None = Field(default=None, ge=0)
    page_range: tuple[int, int] | None = None
    content: str | None = Field(default=None, repr=False)
    asset_refs: tuple[str, ...] = Field(default=(), repr=False)
    asset_sha256: tuple[str, ...] = Field(default=(), repr=False)
    retrieval_branches: tuple[Literal["text_dense", "text_sparse", "multimodal_dense"], ...]

    @model_validator(mode="after")
    def ordered_page_range(self) -> KnowledgeCandidate:
        if self.page_range is not None:
            first, last = self.page_range
            if (
                first < 0
                or last < first
                or (self.page_index is not None and not first <= self.page_index <= last)
            ):
                raise ValueError("retrieved page range is inconsistent")
        return self


def _retrieval_filter(
    knowledge_base_ids: tuple[UUID, ...], version_ids: tuple[UUID, ...]
) -> models.Filter:
    if not knowledge_base_ids or not version_ids:
        raise ValueError("Qdrant retrieval requires explicit base and version scope")
    return models.Filter(
        must=[
            models.FieldCondition(
                key="knowledge_base_id",
                match=models.MatchAny(
                    any=[
                        str(item)
                        for item in sorted(set(knowledge_base_ids), key=lambda item: item.hex)
                    ]
                ),
            ),
            models.FieldCondition(
                key="version_id",
                match=models.MatchAny(
                    any=[str(item) for item in sorted(set(version_ids), key=lambda item: item.hex)]
                ),
            ),
        ]
    )


class SparseVectorValues(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    indices: tuple[int, ...]
    values: tuple[float, ...]


class KnowledgePayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    knowledge_base_id: UUID
    document_id: UUID
    version_id: UUID
    source_kind: SourceKind
    point_kind: PointKind
    block_id: UUID
    parent_block_id: UUID | None = None
    block_ids: tuple[UUID, ...] = ()
    chunk_id: UUID | None = None
    chunk_ordinal: int | None = Field(default=None, ge=0)
    page_index: int | None = None
    page_range: tuple[int, int] | None = None
    bbox: tuple[float, float, float, float] | None = None
    bbox_list: tuple[tuple[float, float, float, float], ...] = ()
    section_path: tuple[str, ...] = ()
    reading_order: int = Field(default=0, ge=0)
    block_role: str = "content"
    content: str | None = None
    text_format: str | None = None
    caption: tuple[str, ...] = ()
    footnote: tuple[str, ...] = ()
    source_filename: str
    source_mime_type: str
    source_sha256: str = Field(min_length=64, max_length=64)
    asset_refs: tuple[str, ...] = ()
    asset_sha256: tuple[str, ...] = ()
    mineru_model: str | None = None
    mineru_output_version: str | None = None
    raw_block: dict[str, object]
    raw_block_sha256: str = Field(min_length=64, max_length=64)
    raw_redactions: tuple[dict[str, str], ...] = ()
    created_at: datetime

    @field_validator("raw_block")
    @classmethod
    def raw_projection_is_safe(cls, value: dict[str, object]) -> dict[str, object]:
        _validate_safe_projection(value)
        return value


@dataclass(frozen=True, slots=True)
class KnowledgePoint:
    point_id: UUID
    vectors: dict[str, tuple[float, ...] | SparseVectorValues]
    payload: KnowledgePayload

    def __post_init__(self) -> None:
        if not self.vectors or not set(self.vectors) <= _VECTOR_NAMES:
            raise ValueError("knowledge point has invalid vector names")
        for name, vector in self.vectors.items():
            if isinstance(vector, SparseVectorValues):
                if (
                    name != "text_sparse"
                    or not vector.indices
                    or tuple(sorted(vector.indices)) != vector.indices
                    or len(set(vector.indices)) != len(vector.indices)
                    or len(vector.indices) != len(vector.values)
                    or not all(math.isfinite(value) for value in vector.values)
                ):
                    raise ValueError("knowledge point has invalid sparse vector")
                continue
            expected = 1536 if name == "text_dense" else 768
            if (
                name == "text_sparse"
                or len(vector) != expected
                or not all(math.isfinite(value) for value in vector)
            ):
                raise ValueError("knowledge point has invalid dense vector")

    def as_qdrant(self) -> models.PointStruct:
        vectors: dict[
            str,
            list[float]
            | models.SparseVector
            | list[list[float]]
            | models.Document
            | models.Image
            | models.InferenceObject,
        ] = {}
        for name, vector in self.vectors.items():
            if isinstance(vector, SparseVectorValues):
                vectors[name] = models.SparseVector(
                    indices=list(vector.indices), values=list(vector.values)
                )
            else:
                vectors[name] = list(vector)
        return models.PointStruct(
            id=self.point_id,
            vector=vectors,
            payload=self.payload.model_dump(mode="json", exclude_none=True),
        )


@dataclass(frozen=True, slots=True)
class PointVerification:
    verified_ids: tuple[UUID, ...]
    vector_names: dict[UUID, frozenset[str]]
    version_ids: dict[UUID, UUID]


class QdrantKnowledgeStore:
    def __init__(
        self,
        client: Any,
        *,
        collection_name: str = "knowledge",
        batch_size: int = QDRANT_WRITE_POLICY.max_batch_points,
        max_point_bytes: int = QDRANT_WRITE_POLICY.max_point_json_bytes,
        max_request_bytes: int = QDRANT_WRITE_POLICY.max_request_json_bytes,
        write_concurrency: int = QDRANT_WRITE_POLICY.max_parallel_writes,
    ) -> None:
        if (
            batch_size < 1
            or max_point_bytes < 1
            or max_request_bytes < max_point_bytes
            or write_concurrency < 1
        ):
            raise ValueError("Qdrant write budgets must be positive")
        self.client = client
        self.collection_name = collection_name
        self.batch_size = batch_size
        self.max_point_bytes = max_point_bytes
        self.max_request_bytes = max_request_bytes
        self.write_concurrency = write_concurrency
        self._write_semaphore = asyncio.Semaphore(write_concurrency)
        self._schema_ready = False

    async def verify_search_schema(self) -> None:
        """Read-only retrieval readiness check; never creates a collection or index."""

        try:
            if not await self.client.collection_exists(self.collection_name):
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH)
            info = await self.client.get_collection(self.collection_name)
            _validate_schema(info)
            self._schema_ready = True
        except QdrantIntegrationError:
            raise
        except Exception:  # noqa: BLE001 -- Qdrant details stay private.
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE) from None

    async def search(self, request: KnowledgeVectorSearch) -> tuple[KnowledgeCandidate, ...]:
        """Use Qdrant's top-level RRF order; branch queries supply provenance only."""

        if not request.knowledge_base_ids or not request.version_ids:
            return ()
        if not self._schema_ready or request.branch_limit <= request.final_limit:
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH)
        exact = _retrieval_filter(request.knowledge_base_ids, request.version_ids)
        sparse_params = models.SearchParams(idf=models.IdfCorpusParams(corpus=exact))
        dense_query = list(request.embeddings.text_dense.values)
        sparse_query = models.SparseVector(
            indices=list(request.embeddings.text_sparse.indices),
            values=list(request.embeddings.text_sparse.values),
        )
        multimodal_query = list(request.embeddings.multimodal_dense.values)
        branches = [
            models.Prefetch(
                query=dense_query,
                using="text_dense",
                filter=exact,
                limit=request.branch_limit,
            ),
            models.Prefetch(
                query=sparse_query,
                using="text_sparse",
                filter=exact,
                params=sparse_params,
                limit=request.branch_limit,
            ),
            models.Prefetch(
                query=multimodal_query,
                using="multimodal_dense",
                filter=exact,
                limit=request.branch_limit,
            ),
        ]
        branches = [branch for branch in branches if branch.using in request.branch_names]
        batch = [
            models.QueryRequest(
                prefetch=branches,
                query=models.RrfQuery(rrf=models.Rrf()),
                filter=exact,
                limit=request.final_limit,
                with_vector=False,
                with_payload=list(_RETRIEVAL_PAYLOAD_FIELDS),
            ),
            *[
                models.QueryRequest(
                    query=branch.query,
                    using=branch.using,
                    filter=exact,
                    params=branch.params,
                    limit=request.branch_limit,
                    with_vector=False,
                    with_payload=False,
                )
                for branch in branches
            ],
        ]
        try:
            responses = await self.client.query_batch_points(
                collection_name=self.collection_name,
                requests=batch,
                timeout=45,
            )
        except Exception:  # noqa: BLE001 -- Qdrant response details remain private.
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE) from None
        if len(responses) != len(branches) + 1:
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH)
        candidate_ids = [{str(point.id) for point in response.points} for response in responses[1:]]
        results: list[KnowledgeCandidate] = []
        seen: set[str] = set()
        for point in responses[0].points:
            point_key = str(point.id)
            if point_key in seen:
                continue
            seen.add(point_key)
            matched = tuple(
                name
                for name, branch_ids in zip(request.branch_names, candidate_ids, strict=True)
                if point_key in branch_ids
            )
            if not matched:
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH)
            try:
                payload = point.payload
                if not isinstance(payload, dict):
                    raise TypeError("missing retrieval payload")
                candidate = KnowledgeCandidate.model_validate(
                    {
                        "point_id": point.id,
                        "knowledge_base_id": payload.get("knowledge_base_id"),
                        "document_id": payload.get("document_id"),
                        "version_id": payload.get("version_id"),
                        "point_kind": payload.get("point_kind"),
                        "page_index": payload.get("page_index"),
                        "page_range": payload.get("page_range"),
                        "content": payload.get("content"),
                        "asset_refs": payload.get("asset_refs", ()),
                        "asset_sha256": payload.get("asset_sha256", ()),
                        "retrieval_branches": matched,
                    }
                )
                if (
                    candidate.knowledge_base_id not in request.knowledge_base_ids
                    or candidate.version_id not in request.version_ids
                ):
                    raise ValueError("candidate outside exact frozen scope")
            except Exception:  # noqa: BLE001 -- malformed payload stays private.
                raise QdrantIntegrationError(
                    KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH
                ) from None
            results.append(candidate)
        return tuple(results)

    async def ensure_schema(self) -> None:
        try:
            exists = await self.client.collection_exists(self.collection_name)
            if not exists:
                await self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config={
                        "text_dense": models.VectorParams(
                            size=1536, distance=models.Distance.COSINE
                        ),
                        "multimodal_dense": models.VectorParams(
                            size=768, distance=models.Distance.COSINE
                        ),
                    },
                    sparse_vectors_config={
                        "text_sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)
                    },
                    shard_number=1,
                )
                for field, schema in _PAYLOAD_INDEXES.items():
                    result = await self.client.create_payload_index(
                        self.collection_name,
                        field,
                        field_schema=schema,
                        wait=True,
                    )
                    _require_completed(result)
            info = await self.client.get_collection(self.collection_name)
            _validate_schema(info)
            self._schema_ready = True
        except QdrantIntegrationError:
            raise
        except Exception:  # noqa: BLE001 -- Qdrant response details stay private.
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE) from None

    async def upsert_points(
        self, knowledge_base_id: UUID, points: tuple[KnowledgePoint, ...]
    ) -> None:
        if not self._schema_ready:
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH)
        if any(point.payload.knowledge_base_id != knowledge_base_id for point in points):
            raise ValueError("Qdrant write crossed a knowledge-base boundary")
        batches = _point_batches(
            points, self.batch_size, self.max_point_bytes, self.max_request_bytes
        )

        async def write(batch: tuple[KnowledgePoint, ...]) -> None:
            async with self._write_semaphore:
                try:
                    result = await self.client.upsert(
                        self.collection_name,
                        [point.as_qdrant() for point in batch],
                        wait=True,
                    )
                    _require_completed(result)
                except QdrantIntegrationError:
                    raise
                except Exception:  # noqa: BLE001 -- Qdrant response details stay private.
                    raise QdrantIntegrationError(
                        KnowledgeErrorCategory.QDRANT_WRITE_FAILED
                    ) from None

        await asyncio.gather(*(write(batch) for batch in batches))

    async def verify_points(
        self, knowledge_base_id: UUID, point_ids: tuple[UUID, ...]
    ) -> PointVerification:
        try:
            rows = await self.client.retrieve(
                self.collection_name,
                list(point_ids),
                with_payload=True,
                with_vectors=True,
            )
        except Exception:  # noqa: BLE001 -- Qdrant response details stay private.
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE) from None
        by_id = {UUID(str(row.id)): row for row in rows}
        if set(by_id) != set(point_ids):
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED)
        names: dict[UUID, frozenset[str]] = {}
        versions: dict[UUID, UUID] = {}
        for point_id in point_ids:
            row = by_id[point_id]
            if row.payload.get("knowledge_base_id") != str(knowledge_base_id):
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED)
            if not isinstance(row.vector, dict) or not row.vector:
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED)
            names[point_id] = frozenset(row.vector)
            try:
                versions[point_id] = UUID(str(row.payload["version_id"]))
            except (KeyError, TypeError, ValueError):
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED) from None
        return PointVerification(point_ids, names, versions)

    async def delete_document(self, knowledge_base_id: UUID, document_id: UUID) -> None:
        await self._delete(_scope(knowledge_base_id, document_id=document_id))

    async def delete_base(self, knowledge_base_id: UUID) -> None:
        await self._delete(_scope(knowledge_base_id))

    async def delete_version(
        self, knowledge_base_id: UUID, document_id: UUID, version_id: UUID
    ) -> None:
        await self._delete(
            _scope(knowledge_base_id, document_id=document_id, version_id=version_id)
        )

    async def count_version(
        self, knowledge_base_id: UUID, document_id: UUID, version_id: UUID
    ) -> int:
        try:
            result = await self.client.count(
                self.collection_name,
                count_filter=_scope(
                    knowledge_base_id, document_id=document_id, version_id=version_id
                ),
                exact=True,
            )
            count = result.count
            if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE)
            return count
        except Exception:  # noqa: BLE001 - safe vector boundary.
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE) from None

    async def _delete(self, scope: models.Filter) -> None:
        try:
            result = await self.client.delete(
                self.collection_name,
                models.FilterSelector(filter=scope),
                wait=True,
            )
            _require_completed(result)
            remaining = await self.client.count(
                self.collection_name,
                count_filter=scope,
                exact=True,
            )
            if remaining.count != 0:
                raise QdrantIntegrationError(KnowledgeErrorCategory.DELETE_INCOMPLETE)
        except QdrantIntegrationError:
            raise
        except Exception:  # noqa: BLE001 -- Qdrant response details stay private.
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED) from None


_PAYLOAD_INDEXES: dict[str, object] = {
    "knowledge_base_id": models.KeywordIndexParams(
        type=models.KeywordIndexType.KEYWORD, is_tenant=True
    ),
    "document_id": models.PayloadSchemaType.UUID,
    "version_id": models.PayloadSchemaType.UUID,
    "point_kind": models.PayloadSchemaType.KEYWORD,
    "page_index": models.PayloadSchemaType.INTEGER,
}


def _validate_schema(info: Any) -> None:
    vectors = info.config.params.vectors
    sparse = info.config.params.sparse_vectors
    valid = (
        isinstance(vectors, dict)
        and set(vectors) == {"text_dense", "multimodal_dense"}
        and vectors["text_dense"].size == 1536
        and vectors["text_dense"].distance == models.Distance.COSINE
        and vectors["multimodal_dense"].size == 768
        and vectors["multimodal_dense"].distance == models.Distance.COSINE
        and isinstance(sparse, dict)
        and set(sparse) == {"text_sparse"}
        and sparse["text_sparse"].modifier == models.Modifier.IDF
        and set(info.payload_schema) == set(_PAYLOAD_INDEXES)
    )
    if valid:
        for field, expected in _PAYLOAD_INDEXES.items():
            actual = info.payload_schema[field]
            expected_type = (
                models.PayloadSchemaType.KEYWORD
                if isinstance(expected, models.KeywordIndexParams)
                else expected
            )
            if actual.data_type != expected_type:
                valid = False
                break
            if field == "knowledge_base_id" and not (
                actual.params is not None and actual.params.is_tenant is True
            ):
                valid = False
                break
    if not valid:
        raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH)


def _scope(
    knowledge_base_id: UUID, *, document_id: UUID | None = None, version_id: UUID | None = None
) -> models.Filter:
    conditions = [
        models.FieldCondition(
            key="knowledge_base_id", match=models.MatchValue(value=str(knowledge_base_id))
        )
    ]
    if document_id is not None:
        conditions.append(
            models.FieldCondition(
                key="document_id", match=models.MatchValue(value=str(document_id))
            )
        )
    if version_id is not None:
        conditions.append(
            models.FieldCondition(key="version_id", match=models.MatchValue(value=str(version_id)))
        )
    return models.Filter(must=cast(Any, conditions))


def _require_completed(result: Any) -> None:
    if getattr(result, "status", None) != models.UpdateStatus.COMPLETED:
        raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED)


def _point_batches(
    points: tuple[KnowledgePoint, ...],
    batch_size: int,
    max_point_bytes: int,
    max_request_bytes: int,
) -> tuple[tuple[KnowledgePoint, ...], ...]:
    batches: list[tuple[KnowledgePoint, ...]] = []
    current: list[KnowledgePoint] = []
    current_bytes = 16
    for point in points:
        encoded = len(
            json.dumps(
                point.as_qdrant().model_dump(mode="json", exclude_none=True),
                separators=(",", ":"),
            ).encode()
        )
        if encoded > max_point_bytes:
            raise ValueError("Qdrant point exceeds the point byte budget")
        if current and (len(current) >= batch_size or current_bytes + encoded > max_request_bytes):
            batches.append(tuple(current))
            current = []
            current_bytes = 16
        current.append(point)
        current_bytes += encoded + 1
    if current:
        batches.append(tuple(current))
    return tuple(batches)


def _validate_safe_projection(value: object, *, key: str = "") -> None:
    if key and _FORBIDDEN_RAW_KEY.search(key):
        raise ValueError("raw block projection contains a forbidden key")
    if isinstance(value, dict):
        for child_key, child in value.items():
            _validate_safe_projection(child, key=child_key)
    elif isinstance(value, list):
        for child in value:
            _validate_safe_projection(child)
    elif isinstance(value, str):
        lowered = value.strip().lower()
        if (
            len(value.encode()) > 65_536
            or lowered.startswith(("http://", "https://", "data:"))
            or value.startswith(("/", "\\\\"))
            or _ABSOLUTE_WINDOWS_PATH.match(value)
        ):
            raise ValueError("raw block projection contains an unsafe string")
