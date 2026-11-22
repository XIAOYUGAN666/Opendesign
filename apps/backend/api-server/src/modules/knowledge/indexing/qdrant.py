from __future__ import annotations

import asyncio
from collections.abc import Iterable, Iterator
from typing import Any
from uuid import UUID

from qdrant_client import AsyncQdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from src.modules.knowledge.composition import RequestGuard
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.indexing.profile import KnowledgeIndexProfile
from src.modules.knowledge.integrations.qdrant import QdrantIntegrationError

DENSE_VECTOR = "dense"
_KEYWORDS = (
    "knowledge_base_id",
    "kind",
    "role",
    "scope",
    "encoding_id",
    "dense_space_id",
    "key",
    "slug",
    "category",
    "date_precision",
    "printed_label",
    "section_path",
    "sheet_name",
    "web_fragment",
    "block_type",
    "standard_number",
    "clause_number",
)
_UUIDS = (
    "document_id",
    "source_revision_id",
    "canonical_revision_id",
    "source_revision_ids",
    "canonical_revision_ids",
    "chunk_id",
    "record_id",
    "artifact_version_id",
    "source_document_ids",
    "source_chunk_ids",
    "parent_id",
    "from_id",
    "to_id",
)
_INTEGERS = ("physical_page", "slide_number", "paragraph", "metadata_revision", "ordinal")
_SCHEMAS = {
    "text": models.PayloadSchemaType.KEYWORD,
    "text_list": models.PayloadSchemaType.KEYWORD,
    "integer": models.PayloadSchemaType.INTEGER,
    "number": models.PayloadSchemaType.FLOAT,
    "boolean": models.PayloadSchemaType.BOOL,
    "date": models.PayloadSchemaType.DATETIME,
}
_TEXT_INDEX = models.TextIndexParams(
    type=models.TextIndexType.TEXT, tokenizer=models.TokenizerType.MULTILINGUAL, scoring=True
)
_FIELDS: dict[str, Any] = {
    **dict.fromkeys(_KEYWORDS, models.PayloadSchemaType.KEYWORD),
    **dict.fromkeys(_UUIDS, models.PayloadSchemaType.UUID),
    **dict.fromkeys(_INTEGERS, models.PayloadSchemaType.INTEGER),
    "knowledge_base_id": models.KeywordIndexParams(
        type=models.KeywordIndexType.KEYWORD, is_tenant=True
    ),
    "date": models.PayloadSchemaType.DATETIME,
    "verified": models.PayloadSchemaType.BOOL,
    "media": models.PayloadSchemaType.BOOL,
    "cell_spans[].sheet_name": models.PayloadSchemaType.KEYWORD,
    **dict.fromkeys(
        (
            "cell_spans[].row_first",
            "cell_spans[].row_last",
            "cell_spans[].column_first",
            "cell_spans[].column_last",
        ),
        models.PayloadSchemaType.INTEGER,
    ),
    "search_text": _TEXT_INDEX,
}
_REQUEST_BYTES = 8_000_000


def _batches(points: Iterable[models.PointStruct]) -> Iterator[tuple[models.PointStruct, ...]]:
    batch: list[models.PointStruct] = []
    total = 0
    for point in points:
        size = len(point.model_dump_json().encode()) + 1
        if size >= _REQUEST_BYTES:
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED)
        if batch and (len(batch) == 64 or total + size > _REQUEST_BYTES):
            yield tuple(batch)
            batch = []
            total = 0
        total += size
        batch.append(point)
    if batch:
        yield tuple(batch)


class KnowledgeQdrantIndex:
    def __init__(self, client: AsyncQdrantClient) -> None:
        self.client = client
        self._locks: dict[str, asyncio.Lock] = {}
        self._fields: dict[str, set[str]] = {}

    async def ensure(self, profile: KnowledgeIndexProfile) -> None:
        name = profile.collection
        lock = self._locks.setdefault(name, asyncio.Lock())
        async with lock:
            if name in self._fields:
                return
            vector = models.VectorParams(
                size=profile.encoding.dimensions, distance=models.Distance.COSINE
            )
            try:
                if not await self.client.collection_exists(name):
                    await self.client.create_collection(name, vectors_config={DENSE_VECTOR: vector})
            except UnexpectedResponse as error:
                if error.status_code != 409:
                    raise
            collection = await self.client.get_collection(name)
            vectors = collection.config.params.vectors
            if not isinstance(vectors, dict) or DENSE_VECTOR not in vectors:
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH)
            dense = vectors[DENSE_VECTOR]
            if (dense.size, dense.distance) != (vector.size, vector.distance):
                raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH)
            for key, schema in _FIELDS.items():
                actual = collection.payload_schema.get(key)
                if actual is None:
                    await self.client.create_payload_index(
                        name, key, field_schema=schema, wait=True
                    )
                elif (
                    actual.data_type.value
                    != (
                        schema.value
                        if isinstance(schema, models.PayloadSchemaType)
                        else schema.type.value
                    )
                    or key == "search_text"
                    and (
                        not isinstance(actual.params, models.TextIndexParams)
                        or not actual.params.scoring
                        or actual.params.tokenizer != models.TokenizerType.MULTILINGUAL
                    )
                ):
                    raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_SCHEMA_MISMATCH)
            self._fields[name] = set(collection.payload_schema) | set(_FIELDS)

    async def put(
        self,
        profile: KnowledgeIndexProfile,
        points: Iterable[models.PointStruct],
        *,
        guard: RequestGuard | None = None,
    ) -> tuple[UUID, ...]:
        await self.ensure(profile)
        name = profile.collection
        ids: list[UUID] = []
        for batch in _batches(points):
            metadata = [
                value
                for point in batch
                if isinstance(value := (point.payload or {}).get("metadata"), dict)
            ]
            if metadata:
                await self._index_metadata(name, metadata)
            for attempt in range(3):
                if guard:
                    await guard()
                try:
                    result = await self.client.upsert(
                        name,
                        points=list(batch),
                        wait=True,
                        ordering=models.WriteOrdering.STRONG,
                    )
                    if result.status == models.UpdateStatus.COMPLETED:
                        break
                except UnexpectedResponse as error:
                    if (
                        error.status_code is not None
                        and error.status_code < 500
                        and error.status_code != 429
                    ):
                        raise QdrantIntegrationError(
                            KnowledgeErrorCategory.QDRANT_WRITE_FAILED
                        ) from None
                except ResponseHandlingException:
                    pass
                if attempt == 2:
                    raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED)
                await asyncio.sleep(0.1 * 2**attempt)
            ids.extend(UUID(str(point.id)) for point in batch)
        return tuple(ids)

    async def _index_metadata(self, name: str, payloads: list[dict[str, Any]]) -> None:
        schema = {
            f"metadata.{kind}.{field}": _SCHEMAS[kind]
            for payload in payloads
            for kind, fields in payload.items()
            for field in fields
        }
        async with self._locks[name]:
            current = self._fields[name]
            for field in schema.keys() - current:
                await self.client.create_payload_index(
                    name, field, field_schema=schema[field], wait=True
                )
                current.add(field)

    async def remove(self, profile: KnowledgeIndexProfile, ids: tuple[UUID, ...]) -> None:
        await self.remove_points(profile.collection, tuple(str(value) for value in ids))

    async def remove_points(self, collection: str, ids: tuple[str, ...]) -> None:
        if not ids or not await self.client.collection_exists(collection):
            return
        for start in range(0, len(ids), 256):
            await self.client.delete(
                collection,
                points_selector=models.PointIdsList(points=list(ids[start : start + 256])),
                wait=True,
                ordering=models.WriteOrdering.STRONG,
            )
