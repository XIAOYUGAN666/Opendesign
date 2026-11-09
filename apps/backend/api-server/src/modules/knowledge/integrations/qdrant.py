"""Generation-scoped Qdrant adapter; PostgreSQL owns generation allocation/publication."""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from typing import Any, Literal, cast
from uuid import UUID, uuid5

from qdrant_client import models

from src.modules.knowledge.composition import (
    EmbeddingBatch,
    representation_vector_space,
    validate_representation_embeddings,
)
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.provider_policy import QDRANT_WRITE_POLICY
from src.modules.knowledge.representation.types import (
    IndexCoverage,
    RepresentationManifest,
    RepresentationUnit,
)
from src.modules.knowledge.retrieval.contracts import SourceLocation
from src.modules.knowledge.retrieval.profile import RepresentationProfile, canonical_json_bytes


class QdrantIntegrationError(RuntimeError):
    def __init__(self, category: KnowledgeErrorCategory) -> None:
        self.category = category
        super().__init__(category.value)


RecallBranch = Literal["lexical", "text_dense", "visual_dense", "exact"]


@dataclass(frozen=True, slots=True)
class RecallPoint:
    canonical_id: UUID
    representation_id: UUID
    score: float | None = field(default=None, compare=False)


def generation_collection(generation_id: UUID) -> str:
    if not isinstance(generation_id, UUID):
        raise TypeError("generation identity must be allocated")
    return f"knowledge_generation_{generation_id.hex}"


def representation_point_id(generation_id: UUID, representation_id: UUID) -> UUID:
    return uuid5(generation_id, str(representation_id))


_PAYLOAD_INDEXES: dict[str, Any] = {
    "knowledge_base_id": models.KeywordIndexParams(
        type=models.KeywordIndexType.KEYWORD, is_tenant=True
    ),
    **{
        key: models.PayloadSchemaType.UUID
        for key in (
            "document_id",
            "source_revision_id",
            "canonical_revision_id",
            "generation_id",
            "representation_id",
            "entity_id",
            "parent_entity_id",
        )
    },
    **{
        key: models.PayloadSchemaType.KEYWORD
        for key in (
            "profile_sha256",
            "input_sha256",
            "representation_kind",
            "entity_kind",
            "printed_label",
            "identifiers",
            "language",
            "math_type",
            "section_path",
            "block_type",
            "sheet_name",
            "slide_object_id",
            "web_fragment",
        )
    },
    "effective": models.PayloadSchemaType.BOOL,
    "physical_page": models.PayloadSchemaType.INTEGER,
    "slide_number": models.PayloadSchemaType.INTEGER,
    "paragraph": models.PayloadSchemaType.INTEGER,
    "search_text": models.TextIndexParams(
        type=models.TextIndexType.TEXT, tokenizer=models.TokenizerType.MULTILINGUAL, scoring=True
    ),
}


_HNSW_M = 16


def _default(value: Any, default: Any) -> Any:
    return default if value is None else value


def _scoring_kind(value: Any) -> str | None:
    if value is True:
        return models.TextScoringType.BM25.value
    if value is None or value is False:
        return None
    return (
        str(getattr(value, "type", "unsupported"))
        if not isinstance(value, models.TextScoringParams)
        else value.type.value
    )


def _payload_semantics(kind: models.PayloadSchemaType, params: Any) -> dict[str, Any]:
    # SDK 1.20 field descriptions and server v1.20 tokenizer/index source define
    # these effective defaults; storage placement does not change matching.
    result: dict[str, Any] = {
        "type": kind.value,
        "nested": getattr(params, "nested", None),
        "enable_hnsw": _default(getattr(params, "enable_hnsw", None), True),
    }
    if kind in {models.PayloadSchemaType.KEYWORD, models.PayloadSchemaType.UUID}:
        result["is_tenant"] = _default(getattr(params, "is_tenant", None), False)
    if kind == models.PayloadSchemaType.KEYWORD:
        result["prefix"] = _default(getattr(params, "prefix", None), False)
    if kind == models.PayloadSchemaType.INTEGER:
        for name, default in (("lookup", True), ("range", True), ("is_principal", False)):
            result[name] = _default(getattr(params, name, None), default)
    if kind == models.PayloadSchemaType.TEXT:
        scoring = _scoring_kind(getattr(params, "scoring", None))
        stemmer = getattr(params, "stemmer", None)
        if isinstance(stemmer, models.DisabledStemmerParams):
            stemmer = None
        stopwords = getattr(params, "stopwords", None)
        if (
            isinstance(stopwords, models.StopwordsSet)
            and not stopwords.languages
            and not stopwords.custom
        ):
            stopwords = None
        result.update(
            {
                "tokenizer": _default(
                    getattr(params, "tokenizer", None), models.TokenizerType.WORD
                ).value,
                "min_token_len": getattr(params, "min_token_len", None),
                "max_token_len": getattr(params, "max_token_len", None),
                "lowercase": _default(getattr(params, "lowercase", None), True),
                "ascii_folding": _default(getattr(params, "ascii_folding", None), False),
                # Native BM25 records positions and enables phrases even if omitted.
                "phrase_matching": bool(getattr(params, "phrase_matching", None))
                or scoring is not None,
                "scoring": scoring,
                "stemmer": stemmer.model_dump(mode="json") if stemmer is not None else None,
                "stopwords": stopwords.model_dump(mode="json")
                if stopwords is not None and hasattr(stopwords, "model_dump")
                else stopwords,
            }
        )
    return result


def _expected_vectors(profile: RepresentationProfile) -> dict[str, models.VectorParams]:
    return {
        "text_dense": models.VectorParams(
            size=profile.text_dimensions, distance=models.Distance.COSINE
        ),
        "visual_dense": models.VectorParams(
            size=profile.visual_dimensions, distance=models.Distance.COSINE
        ),
    }


def _vector_semantics(vector: models.VectorParams) -> dict[str, Any]:
    return {
        "size": vector.size,
        "distance": vector.distance.value,
        "datatype": _default(vector.datatype, models.Datatype.FLOAT32).value,
        "multivector": vector.multivector_config.model_dump(mode="json")
        if vector.multivector_config is not None
        else None,
        "quantization": vector.quantization_config.model_dump(mode="json")
        if vector.quantization_config is not None
        else None,
    }


def _expected_physical_schema(profile: RepresentationProfile) -> dict[str, Any]:
    return {
        "version": "generation-preparation-v1",
        "vectors": {
            key: _vector_semantics(value) for key, value in _expected_vectors(profile).items()
        },
        "payload": {
            key: _payload_semantics(
                value
                if isinstance(value, models.PayloadSchemaType)
                else models.PayloadSchemaType(value.type),
                None if isinstance(value, models.PayloadSchemaType) else value,
            )
            for key, value in _PAYLOAD_INDEXES.items()
        },
        "hnsw": {"m": _HNSW_M, "payload_m": _HNSW_M},
    }


def _preparation_metadata(generation_id: UUID, profile: RepresentationProfile) -> dict[str, Any]:
    expected = _expected_physical_schema(profile)
    return {
        "generation_preparation": {
            "generation_id": str(generation_id),
            "profile_sha256": profile.sha256,
            "schema_version": expected["version"],
            "schema_sha256": hashlib.sha256(canonical_json_bytes(expected)).hexdigest(),
        }
    }


def _schema(
    info: Any, profile: RepresentationProfile, generation_id: UUID, *, incomplete: bool = False
) -> None:
    expected = _expected_physical_schema(profile)
    vectors = info.config.params.vectors
    hnsw = info.config.hnsw_config
    valid = (
        info.config.metadata == _preparation_metadata(generation_id, profile)
        and isinstance(vectors, dict)
        and set(vectors) == set(expected["vectors"])
        and not info.config.params.sparse_vectors
        and info.config.quantization_config is None
        and hnsw.m in ({0, _HNSW_M} if incomplete else {_HNSW_M})
        and _default(hnsw.payload_m, hnsw.m) == hnsw.m
        and set(info.payload_schema) <= set(expected["payload"])
        and (incomplete or set(info.payload_schema) == set(expected["payload"]))
    )
    if valid:
        for key, vector in vectors.items():
            override = vector.hnsw_config
            if _vector_semantics(vector) != expected["vectors"][key] or (
                override is not None
                and (
                    _default(override.m, _HNSW_M) != _HNSW_M
                    or _default(override.payload_m, _HNSW_M) != _HNSW_M
                )
            ):
                valid = False
                break
    if valid:
        for key, actual in info.payload_schema.items():
            if _payload_semantics(actual.data_type, actual.params) != expected["payload"][key]:
                valid = False
                break
    if not valid:
        raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH)


def _completed(result: Any) -> None:
    if getattr(result, "status", None) != models.UpdateStatus.COMPLETED:
        raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED)


def generation_scope(
    knowledge_base_id: UUID,
    generation_id: UUID,
    *,
    document_id: UUID | None = None,
    effective: bool | None = True,
) -> models.Filter:
    values: dict[str, Any] = {
        "knowledge_base_id": str(knowledge_base_id),
        "generation_id": str(generation_id),
    }
    if effective is not None:
        values["effective"] = effective
    if document_id is not None:
        values["document_id"] = str(document_id)
    return models.Filter(
        must=[
            models.FieldCondition(key=k, match=models.MatchValue(value=v))
            for k, v in values.items()
        ]
    )


def _payload(
    manifest: RepresentationManifest, unit: RepresentationUnit, generation_id: UUID
) -> dict[str, Any]:
    ref = unit.content_reference
    location = unit.location
    payload: dict[str, Any] = {
        "knowledge_base_id": str(ref.knowledge_base_id),
        "document_id": str(ref.document_id),
        "source_revision_id": str(manifest.source_revision_id),
        "canonical_revision_id": str(manifest.canonical_revision_id),
        "generation_id": str(generation_id),
        "profile_sha256": manifest.profile.sha256,
        "representation_id": str(unit.representation_id),
        "entity_id": str(unit.entity_id),
        "representation_kind": unit.representation_kind,
        "entity_kind": unit.entity_kind,
        "effective": True,
        "input_sha256": unit.input_sha256,
        "search_text": unit.searchable_text or "",
    }
    if unit.parent_entity_id is not None:
        payload["parent_entity_id"] = str(unit.parent_entity_id)
    payload.update(_exact_location(location))
    # Only predefined exact indexes cross this boundary; no raw provider projection.
    for key in ("identifiers", "language", "math_type", "section_path", "block_type"):
        if key in unit.exact_fields:
            payload[key] = list(unit.exact_fields[key])
    return payload


def _exact_location(location: SourceLocation) -> dict[str, str | int]:
    if location.kind == "page":
        result: dict[str, str | int] = {"physical_page": location.physical_page}
        if location.printed_label is not None:
            result["printed_label"] = location.printed_label
        return result
    if location.kind == "slide":
        result = {"slide_number": location.slide_number}
        if location.object_id is not None:
            result["slide_object_id"] = location.object_id
        return result
    if location.kind == "sheet":
        return {"sheet_name": location.sheet_name}
    if location.kind == "document":
        return {"paragraph": location.paragraph}
    if location.kind == "web" and location.fragment is not None:
        return {"web_fragment": location.fragment}
    return {}


def _points(
    manifest: RepresentationManifest, batch: EmbeddingBatch, generation_id: UUID
) -> tuple[models.PointStruct, ...]:
    validate_representation_embeddings(manifest, batch)
    return tuple(
        models.PointStruct(
            id=representation_point_id(generation_id, u.representation_id),
            vector={
                representation_vector_space(u, manifest.profile)[0]: list(
                    batch.vectors[str(u.representation_id)]
                )
            }
            if str(u.representation_id) in batch.vectors
            else {},
            payload=_payload(manifest, u, generation_id),
        )
        for u in manifest.units
        if str(u.representation_id) in batch.vectors or u.searchable_text is not None
    )


def _point_json_bytes(point: models.PointStruct) -> int:
    return len(
        json.dumps(
            point.model_dump(mode="json", exclude_none=True), separators=(",", ":"), allow_nan=False
        ).encode()
    )


def _bounded_points(
    manifest: RepresentationManifest,
    batch: EmbeddingBatch,
    generation_id: UUID,
) -> tuple[tuple[models.PointStruct, ...], dict[str, str]]:
    failures = dict(batch.failures)
    accepted: list[models.PointStruct] = []
    for point in _points(manifest, batch, generation_id):
        if _point_json_bytes(point) <= QDRANT_WRITE_POLICY.max_point_json_bytes:
            accepted.append(point)
            continue
        payload = cast(dict[str, Any], point.payload)
        key = payload["representation_id"]
        lexical = point.model_copy(update={"vector": {}})
        if payload["representation_kind"] in {"text", "navigation"} and (
            _point_json_bytes(lexical) <= QDRANT_WRITE_POLICY.max_point_json_bytes
        ):
            accepted.append(lexical)
            failures[key] = "dense_payload_too_large"
        else:
            failures[key] = "index_payload_too_large"
    return tuple(accepted), failures


def _batches(points: tuple[models.PointStruct, ...]) -> tuple[tuple[models.PointStruct, ...], ...]:
    result: list[tuple[models.PointStruct, ...]] = []
    current: list[models.PointStruct] = []
    size = 16
    for point in points:
        encoded = _point_json_bytes(point)
        if encoded > QDRANT_WRITE_POLICY.max_point_json_bytes:
            raise ValueError("Qdrant point exceeds byte budget")
        if current and (
            len(current) == QDRANT_WRITE_POLICY.max_batch_points
            or size + encoded + 1 > QDRANT_WRITE_POLICY.max_request_json_bytes
        ):
            result.append(tuple(current))
            current = []
            size = 16
        current.append(point)
        size += encoded + 1
    if current:
        result.append(tuple(current))
    return tuple(result)


class QdrantKnowledgeStore:
    def __init__(self, client: Any) -> None:
        self.client = client
        self._writers = asyncio.Semaphore(QDRANT_WRITE_POLICY.max_parallel_writes)
        self._profiles: dict[UUID, str] = {}

    async def recall(
        self,
        *,
        generation_id: UUID,
        profile_sha256: str,
        base_id: UUID,
        canonical_ids: tuple[UUID, ...],
        branch: RecallBranch,
        query: str | tuple[float, ...] | tuple[str, ...],
        location: SourceLocation | None = None,
        limit: int,
    ) -> tuple[RecallPoint, ...]:
        if not canonical_ids:
            return ()
        if not 1 <= limit <= 200 or not re.fullmatch(r"[0-9a-f]{64}", profile_sha256):
            raise ValueError("invalid recall scope or limit")
        corpus = generation_scope(base_id, generation_id)
        conditions = [
            *(corpus.must or []),
            models.FieldCondition(
                key="profile_sha256", match=models.MatchValue(value=profile_sha256)
            ),
            models.FieldCondition(
                key="canonical_revision_id",
                match=models.MatchAny(any=[str(value) for value in canonical_ids]),
            ),
        ]
        location_fields = _exact_location(location) if location is not None else {}
        conditions.extend(
            models.FieldCondition(key=key, match=models.MatchValue(value=value))
            for key, value in location_fields.items()
        )
        needle: models.TextQuery | list[float] | None
        params = None
        using = None
        if branch == "lexical":
            if not isinstance(query, str) or not query.strip():
                raise ValueError("missing lexical query")
            needle = models.TextQuery(text=query)
            using = "search_text"
            params = models.SearchParams(idf=models.IdfCorpusParams(corpus=corpus))
        elif branch == "exact":
            if not isinstance(query, tuple) or not all(isinstance(value, str) for value in query):
                raise ValueError("invalid exact query")
            if query:
                terms = [str(value) for value in query]
                conditions.append(
                    models.FieldCondition(key="identifiers", match=models.MatchAny(any=terms))
                )
            elif not location_fields:
                raise ValueError("missing exact query")
            needle = None
        else:
            if (
                not isinstance(query, tuple)
                or not query
                or not all(isinstance(value, float) and math.isfinite(value) for value in query)
            ):
                raise ValueError("invalid dense query")
            needle = [float(value) for value in query]
            using = branch
        fields = [
            "knowledge_base_id",
            "generation_id",
            "profile_sha256",
            "canonical_revision_id",
            "representation_id",
            "effective",
        ]
        response = await self.client.query_points(
            generation_collection(generation_id),
            query=needle,
            using=using,
            query_filter=models.Filter(must=conditions),
            search_params=params,
            with_payload=fields,
            with_vectors=False,
            limit=limit,
        )
        allowed = set(canonical_ids)
        found = []
        for point in response.points:
            payload = point.payload or {}
            try:
                canonical_id = UUID(payload["canonical_revision_id"])
                representation_id = UUID(payload["representation_id"])
                if (
                    payload["knowledge_base_id"] != str(base_id)
                    or payload["generation_id"] != str(generation_id)
                    or payload["profile_sha256"] != profile_sha256
                    or payload["effective"] is not True
                    or canonical_id not in allowed
                    or str(point.id)
                    != str(representation_point_id(generation_id, representation_id))
                ):
                    raise ValueError("recall result escaped scope")
            except (KeyError, TypeError, ValueError, AttributeError):
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE) from None
            score = getattr(point, "score", None)
            found.append(
                RecallPoint(
                    canonical_id,
                    representation_id,
                    float(score)
                    if branch != "exact" and isinstance(score, int | float) and math.isfinite(score)
                    else None,
                )
            )
        return tuple(found)

    async def verify_server_capability(self) -> None:
        """Read server information without allocating logical or physical data."""
        try:
            info = await self.client.info()
        except Exception:  # noqa: BLE001 -- SDK transport inputs remain private.
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE) from None
        version = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:\+[A-Za-z0-9.-]+)?", info.version)
        if version is None or tuple(map(int, version.groups())) < (1, 20, 0):
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH)

    async def verify_generation_for_recall(
        self, generation_id: UUID, profile: RepresentationProfile
    ) -> None:
        try:
            info = await self.client.get_collection(generation_collection(generation_id))
        except Exception:  # noqa: BLE001 -- SDK transport inputs remain private.
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE) from None
        _schema(info, profile, generation_id)

    async def ensure_generation(
        self, *, generation_id: UUID, profile: RepresentationProfile
    ) -> None:
        name = generation_collection(generation_id)
        if generation_id in self._profiles and self._profiles[generation_id] != profile.sha256:
            raise ValueError("allocated generation profile changed")
        self._profiles.pop(generation_id, None)
        try:
            if not await self.client.collection_exists(name):
                await self.client.create_collection(
                    collection_name=name,
                    vectors_config=_expected_vectors(profile),
                    shard_number=1,
                    hnsw_config=models.HnswConfigDiff(m=0),
                    metadata=_preparation_metadata(generation_id, profile),
                )
            info = await self.client.get_collection(name)
            # Only atomically marked owned preparation can be resumed. Validate
            # every present setting before completing any missing step.
            _schema(info, profile, generation_id, incomplete=True)
            for field, schema in _PAYLOAD_INDEXES.items():
                if field not in info.payload_schema:
                    _completed(
                        await self.client.create_payload_index(
                            name, field, field_schema=schema, wait=True
                        )
                    )
            if info.config.hnsw_config.m != _HNSW_M and not await self.client.update_collection(
                collection_name=name, hnsw_config=models.HnswConfigDiff(m=_HNSW_M)
            ):
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED)
            _schema(await self.client.get_collection(name), profile, generation_id)
            self._profiles[generation_id] = profile.sha256
        except QdrantIntegrationError:
            raise
        except Exception:  # noqa: BLE001 -- provider transport details stay private.
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE) from None

    def _ready(self, manifest: RepresentationManifest, generation_id: UUID) -> None:
        if self._profiles.get(generation_id) != manifest.profile.sha256:
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH)

    async def read_reusable_embeddings(
        self, manifest: RepresentationManifest, *, generation_id: UUID
    ) -> EmbeddingBatch | None:
        if not 1 <= len(manifest.units) <= 64:
            raise ValueError("published vector reuse requires a bounded partition")
        expected = {
            str(representation_point_id(generation_id, unit.representation_id)): unit
            for unit in manifest.units
        }
        source = manifest.units[0].content_reference
        scope = generation_scope(
            source.knowledge_base_id, generation_id, document_id=source.document_id
        )
        conditions = [
            *(scope.must or []),
            models.HasIdCondition(has_id=list(expected)),
            models.FieldCondition(
                key="canonical_revision_id",
                match=models.MatchValue(value=str(manifest.canonical_revision_id)),
            ),
            models.FieldCondition(
                key="profile_sha256", match=models.MatchValue(value=manifest.profile.sha256)
            ),
        ]
        try:
            await self.verify_generation_for_recall(generation_id, manifest.profile)
            rows, offset = await self.client.scroll(
                generation_collection(generation_id),
                scroll_filter=models.Filter(must=conditions),
                limit=len(expected) + 1,
                with_payload=True,
                with_vectors=True,
            )
        except Exception:  # noqa: BLE001 -- the failed lookup is not reusable evidence.
            return None
        if (
            offset is not None
            or len(rows) != len(expected)
            or {str(row.id) for row in rows} != set(expected)
        ):
            return None
        vectors: dict[str, tuple[float, ...]] = {}
        for row in rows:
            unit = expected[str(row.id)]
            slot, dimensions = representation_vector_space(unit, manifest.profile)
            if row.payload != _payload(manifest, unit, generation_id):
                return None
            if not isinstance(row.vector, dict) or set(row.vector) != {slot}:
                return None
            values = row.vector[slot]
            if (
                not isinstance(values, list)
                or len(values) != dimensions
                or not all(
                    isinstance(value, (int, float)) and math.isfinite(value) for value in values
                )
                or not any(values)
            ):
                return None
            vectors[str(unit.representation_id)] = tuple(values)
        return EmbeddingBatch(
            vectors,
            {},
            (),
            {str(unit.representation_id): unit.input_sha256 for unit in manifest.units},
            manifest.profile.sha256,
            manifest.canonical_revision_id,
            manifest.sha256,
        )

    async def upsert_representations(
        self, manifest: RepresentationManifest, embeddings: EmbeddingBatch, *, generation_id: UUID
    ) -> IndexCoverage:
        self._ready(manifest, generation_id)
        points, _ = _bounded_points(manifest, embeddings, generation_id)
        batches = _batches(points)

        async def write(batch: tuple[models.PointStruct, ...]) -> None:
            async with self._writers:
                try:
                    _completed(
                        await self.client.upsert(
                            generation_collection(generation_id), list(batch), wait=True
                        )
                    )
                except QdrantIntegrationError:
                    raise
                except Exception:  # noqa: BLE001 -- provider transport details stay private.
                    raise QdrantIntegrationError(
                        KnowledgeErrorCategory.QDRANT_WRITE_FAILED
                    ) from None

        # Only two tasks exist even for a large manifest.
        pending = iter(batches)
        stopping = False

        async def writer() -> None:
            for batch in pending:
                if stopping:
                    return
                await write(batch)

        writers = (asyncio.create_task(writer()), asyncio.create_task(writer()))
        group = asyncio.gather(*writers)
        try:
            # The caller's cancellation is handled below, so it cannot interrupt
            # a sibling's asynchronous cleanup by repeatedly cancelling gather.
            await asyncio.shield(group)
        except BaseException:
            stopping = True
            for task in writers:
                if not task.done():
                    task.cancel()
            drain = asyncio.gather(group, *writers, return_exceptions=True)
            while not drain.done():
                try:
                    await asyncio.shield(drain)
                except asyncio.CancelledError:
                    # Keep the operation claim until all owned writers finish,
                    # even if shutdown/cancellation is requested again.
                    continue
            raise
        return await self.verify_representations(manifest, embeddings, generation_id=generation_id)

    async def verify_representations(
        self, manifest: RepresentationManifest, embeddings: EmbeddingBatch, *, generation_id: UUID
    ) -> IndexCoverage:
        self._ready(manifest, generation_id)
        points, failures = _bounded_points(manifest, embeddings, generation_id)
        indexed: list[UUID] = []
        for batch in _batches(points):
            try:
                rows = await self.client.retrieve(
                    generation_collection(generation_id),
                    [p.id for p in batch],
                    with_payload=True,
                    with_vectors=True,
                )
            except Exception:  # noqa: BLE001 -- provider transport details stay private.
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_UNAVAILABLE) from None
            by_id = {str(row.id): row for row in rows}
            expected_ids = {str(p.id) for p in batch}
            if len(by_id) != len(rows) or not set(by_id) <= expected_ids:
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED)
            for point in batch:
                key = cast(dict[str, Any], point.payload)["representation_id"]
                row = by_id.get(str(point.id))
                if row is None:
                    failures[key] = "point_missing"
                    continue
                if row.payload != point.payload:
                    failures[key] = "point_payload_mismatch"
                    continue
                expected_vector = cast(dict[str, list[float]], point.vector)
                if not isinstance(row.vector, dict) or set(row.vector) != set(expected_vector):
                    failures[key] = "vector_slot_mismatch"
                    continue
                if not expected_vector:
                    # Valid lexical evidence remains searchable while dense coverage stays partial.
                    failures.setdefault(key, "embedding_missing")
                    continue
                slot = next(iter(expected_vector))
                values = row.vector[slot]
                if (
                    not isinstance(values, list)
                    or len(values) != len(expected_vector[slot])
                    or not all(isinstance(v, (float, int)) and math.isfinite(v) for v in values)
                    or not any(values)
                ):
                    failures[key] = "vector_invalid"
                    continue
                indexed.append(UUID(key))
        return IndexCoverage(
            generation_id=generation_id,
            canonical_revision_id=manifest.canonical_revision_id,
            expected_representation_ids=tuple(u.representation_id for u in manifest.units),
            indexed_representation_ids=tuple(indexed),
            failures=failures,
        )

    async def delete_document(
        self, knowledge_base_id: UUID, document_id: UUID, *, generation_ids: tuple[UUID, ...]
    ) -> None:
        await self._delete(knowledge_base_id, generation_ids, document_id=document_id)

    async def delete_base(
        self, knowledge_base_id: UUID, *, generation_ids: tuple[UUID, ...]
    ) -> None:
        await self._delete(knowledge_base_id, generation_ids)

    async def _delete(
        self,
        knowledge_base_id: UUID,
        generation_ids: tuple[UUID, ...],
        *,
        document_id: UUID | None = None,
    ) -> None:
        if len(set(generation_ids)) != len(generation_ids):
            raise ValueError("duplicate allocated generation scope")
        try:
            for generation in generation_ids:
                name = generation_collection(generation)
                if not await self.client.collection_exists(name):
                    continue
                scope = generation_scope(
                    knowledge_base_id, generation, document_id=document_id, effective=None
                )
                _completed(
                    await self.client.delete(name, models.FilterSelector(filter=scope), wait=True)
                )
                if (await self.client.count(name, count_filter=scope, exact=True)).count != 0:
                    raise QdrantIntegrationError(KnowledgeErrorCategory.DELETE_INCOMPLETE)
        except QdrantIntegrationError:
            raise
        except Exception:  # noqa: BLE001 -- provider transport details stay private.
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED) from None
