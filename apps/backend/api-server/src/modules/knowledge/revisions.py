"""Prepare immutable candidates outside locks, then publish by compare-and-swap."""

from __future__ import annotations

import json
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path, PurePosixPath
from typing import Any, Literal, cast
from uuid import UUID, uuid4, uuid5

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.manifest import (
    ArtifactManifest,
    read_publication_manifest,
)
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactReference, ArtifactStore
from src.modules.knowledge.composition import (
    KnowledgeIntegrations,
    MultimodalEmbeddingInput,
    TextEmbeddingInput,
)
from src.modules.knowledge.enums import (
    DocumentState,
    KnowledgeBaseState,
    KnowledgeErrorCategory,
    PointKind,
    VersionPublishState,
)
from src.modules.knowledge.exceptions import KnowledgeRevisionConflict
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunker
from src.modules.knowledge.ingestion.stages.indexing import _safe_raw_projection
from src.modules.knowledge.ingestion.stages.normalize import TextFormat
from src.modules.knowledge.integrations.qdrant import (
    KnowledgePayload,
    KnowledgePoint,
    SparseVectorValues,
)
from src.modules.knowledge.management import (
    PROFILE,
    RevisionChunk,
    apply_chunk_command,
    asset_uuid,
    command_hash,
    load_revision,
    save_revision,
)
from src.modules.knowledge.models import (
    KnowledgeBase,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
    KnowledgeMutation,
)
from src.modules.knowledge.schemas import KnowledgeChunkMutationCommand


@dataclass(frozen=True)
class PreparedRevision:
    operation_id: UUID
    base_id: UUID
    document_id: UUID
    base_version_id: UUID
    candidate_id: UUID
    source_version: KnowledgeDocumentVersion
    document: KnowledgeDocument
    rows: tuple[RevisionChunk, ...]
    cache_version: KnowledgeDocumentVersion | None = None


async def try_publish_revision(
    session: AsyncSession,
    *,
    operation_id: UUID,
    expected_current_version_id: UUID | None,
    candidate_version_id: UUID,
) -> bool:
    operation = await session.get(KnowledgeMutation, operation_id, with_for_update=True)
    if (
        operation is None
        or operation.state != "running"
        or operation.candidate_version_id != candidate_version_id
    ):
        raise KnowledgeRevisionConflict()
    document = await session.get(KnowledgeDocument, operation.document_id, with_for_update=True)
    if document is None or document.state != DocumentState.ACTIVE:
        raise KnowledgeRevisionConflict()
    base = await session.get(KnowledgeBase, document.knowledge_base_id)
    if base is None or base.state != KnowledgeBaseState.ACTIVE:
        raise KnowledgeRevisionConflict()
    if document.current_version_id != expected_current_version_id:
        return False
    candidate = await session.get(
        KnowledgeDocumentVersion, candidate_version_id, with_for_update=True
    )
    if (
        candidate is None
        or candidate.document_id != document.id
        or candidate.publish_state != VersionPublishState.PENDING
        or (operation.result_json or {}).get("verifiedCandidateId") != str(candidate_version_id)
    ):
        raise KnowledgeRevisionConflict()
    previous = (
        await session.get(KnowledgeDocumentVersion, expected_current_version_id)
        if expected_current_version_id
        else None
    )
    if previous is not None:
        previous.publish_state = VersionPublishState.SUPERSEDED
    candidate.publish_state = VersionPublishState.PUBLISHED
    candidate.published_at = await session.scalar(select(func.now()))
    document.current_version_id = candidate.id
    operation.state = (
        "partial"
        if any(
            item.get("state") in {"conflict", "failed"}
            for item in (operation.result_json or {}).get("items", [])
        )
        else "applied"
    )
    operation.result_json = {
        **(operation.result_json or {}),
        "publishedVersionId": str(candidate.id),
    }
    return True


class KnowledgeRevisionPublisher:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        artifact_root: Path,
        integrations: KnowledgeIntegrations,
    ) -> None:
        self.session_factory = session_factory
        self.store = ArtifactStore(artifact_root, max_source_bytes=2_147_483_648)
        self.integrations = integrations

    async def run_revision(self, operation_id: UUID) -> None:
        key = int.from_bytes(operation_id.bytes[:8], "big", signed=True)
        async with self.session_factory() as claim:
            if not await claim.scalar(select(func.pg_try_advisory_lock(key))):
                return
            # Session advisory locks belong to the physical connection. Keep this
            # claim transaction (which holds no catalog rows) bound until unlock.
            try:
                for _ in range(8):
                    prepared = await self._prepare(operation_id)
                    if prepared is None:
                        await self._cleanup(operation_id)
                        return
                    await self._materialize(prepared)
                    async with self.session_factory.begin() as session:
                        published = await try_publish_revision(
                            session,
                            operation_id=operation_id,
                            expected_current_version_id=prepared.base_version_id,
                            candidate_version_id=prepared.candidate_id,
                        )
                    if published:
                        await self._cleanup(operation_id)
                        return
                    # Retain this verified cache durably until a rebased candidate publishes.
                raise KnowledgeRevisionConflict()
            except Exception as error:  # noqa: BLE001 - durable safe error boundary, no provider details.
                await self._fail(operation_id, error)
            finally:
                await claim.scalar(select(func.pg_advisory_unlock(key)))

    async def _prepare(self, operation_id: UUID) -> PreparedRevision | None:
        async with self.session_factory.begin() as session:
            operation = await session.get(KnowledgeMutation, operation_id, with_for_update=True)
            if operation is None or operation.state not in {"queued", "running"}:
                return None
            document = await session.get(
                KnowledgeDocument, operation.document_id, with_for_update=True
            )
            base = await session.get(KnowledgeBase, operation.knowledge_base_id)
            if (
                document is None
                or document.state != DocumentState.ACTIVE
                or document.current_version_id is None
                or base is None
                or base.state != KnowledgeBaseState.ACTIVE
            ):
                raise KnowledgeRevisionConflict()
            source = await session.get(KnowledgeDocumentVersion, document.current_version_id)
            if source is None or source.publish_state != VersionPublishState.PUBLISHED:
                raise KnowledgeRevisionConflict()
            command = KnowledgeChunkMutationCommand.model_validate(operation.command_json)
            rows, outcomes = apply_chunk_command(
                await load_revision(session, document.id, source.id),
                command,
                allow_partial=len(command.targets) > 1,
            )
            if not any(item.state == "applied" for item in outcomes):
                conflict = any(item.state == "conflict" for item in outcomes)
                skipped = any(item.state == "skipped" for item in outcomes)
                operation.state = (
                    "partial" if conflict and skipped else "conflict" if conflict else "applied"
                )
                operation.result_json = {
                    **(operation.result_json or {}),
                    "items": [item.model_dump(mode="json") for item in outcomes],
                    "publishedVersionId": str(source.id),
                }
                return None
            prior_result = operation.result_json or {}
            cache_id = prior_result.get("verifiedCandidateId", prior_result.get("cacheCandidateId"))
            cache_version = (
                await session.get(KnowledgeDocumentVersion, UUID(cache_id)) if cache_id else None
            )
            if cache_version is not None and cache_version.document_id != document.id:
                raise KnowledgeRevisionConflict()
            garbage = list(prior_result.get("garbageCandidateIds", []))
            if operation.candidate_version_id is not None:
                garbage.append(str(operation.candidate_version_id))
            candidate = KnowledgeDocumentVersion(
                id=uuid4(),
                document_id=document.id,
                version_number=int(
                    await session.scalar(
                        select(func.max(KnowledgeDocumentVersion.version_number)).where(
                            KnowledgeDocumentVersion.document_id == document.id
                        )
                    )
                    or 0
                )
                + 1,
                source_sha256=source.source_sha256,
                content_fingerprint_sha256=command_hash(
                    [row.model_dump(mode="json") for row in rows]
                ),
                source_mime_type=source.source_mime_type,
                source_size_bytes=source.source_size_bytes,
                mineru_model=source.mineru_model,
                mineru_output_version=source.mineru_output_version,
                artifact_manifest_sha256="0" * 64,
                publish_state=VersionPublishState.PENDING,
                segmented=source.segmented,
                segment_count=source.segment_count,
            )
            session.add(candidate)
            await session.flush()
            await save_revision(session, document.id, candidate.id, rows)
            operation.state = "running"
            operation.candidate_version_id = candidate.id
            operation.result_json = {
                "baseVersionId": str(source.id),
                "items": [item.model_dump(mode="json") for item in outcomes],
                "garbageCandidateIds": list(dict.fromkeys(garbage)),
                "cacheCandidateId": str(cache_version.id) if cache_version else None,
            }
            await session.flush()
            return PreparedRevision(
                operation.id,
                operation.knowledge_base_id,
                document.id,
                source.id,
                candidate.id,
                source,
                document,
                rows,
                cache_version,
            )

    async def _materialize(self, prepared: PreparedRevision) -> None:
        source_ids = ArtifactIds(prepared.base_id, prepared.document_id, prepared.base_version_id)
        ids = ArtifactIds(prepared.base_id, prepared.document_id, prepared.candidate_id)
        records = read_publication_manifest(
            self.store, source_ids, prepared.source_version.artifact_manifest_sha256
        )
        management = next(
            record for record in records if str(record.relative_path) == "manifests/management.json"
        )
        with self.store.open_verified(self.store.reference(source_ids, management)) as source:
            previous = json.load(source)
        if previous.get("profile") != PROFILE:
            raise ValueError("representation profile was not qualified")
        prior_cache = {}
        prior_assets = {}
        prior_records = {}
        prior_ids = None
        if prepared.cache_version is not None:
            prior_ids = ArtifactIds(
                prepared.base_id, prepared.document_id, prepared.cache_version.id
            )
            prior_records = {
                str(record.relative_path): record
                for record in read_publication_manifest(
                    self.store, prior_ids, prepared.cache_version.artifact_manifest_sha256
                )
            }
            record = prior_records["manifests/management.json"]
            with self.store.open_verified(self.store.reference(prior_ids, record)) as source:
                cached = json.load(source)
            if cached.get("profile") != PROFILE:
                raise ValueError("candidate cache profile mismatch")
            prior_cache = cached["representations"]
            prior_assets = cached["assets"]
        copied = []
        for record in records:
            if str(record.relative_path) in {
                "manifests/management.json",
                "manifests/publication.json",
            }:
                continue
            with self.store.open_verified(self.store.reference(source_ids, record)) as source:
                copied.append(self.store.write_immutable(ids, record.relative_path, source))
        assets = {**prior_assets, **previous["assets"]}
        copied_paths = {str(record.relative_path) for record in copied}
        needed = {
            str(asset_id)
            for row in prepared.rows
            for asset_id in getattr(row.content, "asset_ids", ())
        }
        missing = needed - assets.keys()
        if missing:
            from src.modules.knowledge.artifacts.manifest import _read_manifest

            async with self.session_factory() as session:
                intakes = (
                    await session.scalars(
                        select(KnowledgeMutation).where(
                            KnowledgeMutation.knowledge_base_id == prepared.base_id,
                            KnowledgeMutation.document_id == prepared.document_id,
                            KnowledgeMutation.command_json["scope"].as_string() == "image_intake",
                            KnowledgeMutation.state == "applied",
                        )
                    )
                ).all()
                for intake in intakes:
                    result = intake.result_json or {}
                    image = result.get("asset", {})
                    asset_id = image.get("assetId")
                    if asset_id not in missing:
                        continue
                    intake_ids = ArtifactIds(prepared.base_id, prepared.document_id, intake.id)
                    intake_records = _read_manifest(
                        self.store, intake_ids, "artifacts.json", result["manifestSha256"]
                    )
                    record = next(
                        record
                        for record in intake_records
                        if asset_uuid(prepared.document_id, str(record.relative_path))
                        == UUID(asset_id)
                    )
                    with self.store.open_verified(
                        self.store.reference(intake_ids, record)
                    ) as source:
                        copied.append(self.store.write_immutable(ids, record.relative_path, source))
                    assets[asset_id] = record.as_json()
                    copied_paths.add(str(record.relative_path))
        for asset_id in needed:
            asset = assets[asset_id]
            path = asset["relativePath"]
            if path not in copied_paths:
                if prior_ids is None:
                    raise ValueError("candidate asset is not owned")
                record = prior_records[path]
                with self.store.open_verified(self.store.reference(prior_ids, record)) as source:
                    copied.append(self.store.write_immutable(ids, record.relative_path, source))
                copied_paths.add(path)
        points = []
        representations = {}
        for row in prepared.rows:
            # Disabled/tombstoned evidence remains immutable but is excluded from this index.
            cached = previous["representations"].get(str(row.chunk_id))
            alternative = prior_cache.get(str(row.chunk_id))
            if alternative is not None and alternative["input_sha256"] == row.input_sha256:
                cached = alternative
            if row.deleted or not row.enabled:
                if cached is not None:
                    representations[str(row.chunk_id)] = cached
                continue
            if cached is not None and cached["input_sha256"] == row.input_sha256:
                pieces = cached["points"]
            else:
                pieces = await self._embed(row, ids, assets)
            representations[str(row.chunk_id)] = {
                "input_sha256": row.input_sha256,
                "points": pieces,
            }
            for ordinal, piece in enumerate(pieces):
                vectors = {
                    name: SparseVectorValues.model_validate(value)
                    if name == "text_sparse"
                    else tuple(value)
                    for name, value in piece["vectors"].items()
                }
                points.append(
                    self._point(prepared, row, ordinal, piece.get("content"), vectors, assets)
                )
        vector_store = self.integrations.vector_store
        await vector_store.ensure_schema()
        if points:
            await vector_store.upsert_points(prepared.base_id, tuple(points))
            verification = await vector_store.verify_points(
                prepared.base_id, tuple(point.point_id for point in points)
            )
            if set(verification.verified_ids) != {point.point_id for point in points} or any(
                verification.version_ids[point.point_id] != prepared.candidate_id
                or verification.vector_names[point.point_id] != frozenset(point.vectors)
                for point in points
            ):
                raise ValueError("candidate point verification failed")
        if await vector_store.count_version(
            prepared.base_id, prepared.document_id, prepared.candidate_id
        ) != len(points):
            raise ValueError("candidate point count mismatch")
        snapshot = {
            "profile": PROFILE,
            "chunks": [row.model_dump(mode="json") for row in prepared.rows],
            "representations": representations,
            "assets": assets,
            "exclusions": [
                {
                    "chunkId": str(row.chunk_id),
                    "reason": "deleted-by-user" if row.deleted else "disabled-by-user",
                }
                for row in prepared.rows
                if row.deleted or not row.enabled
            ],
        }
        copied.append(
            self.store.write_immutable(
                ids,
                PurePosixPath("manifests/management.json"),
                BytesIO(
                    json.dumps(
                        snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                    ).encode()
                ),
            )
        )
        publication = self.store.write_immutable(
            ids,
            PurePosixPath("manifests/publication.json"),
            BytesIO(ArtifactManifest(tuple(copied)).to_bytes()),
        )
        async with self.session_factory.begin() as session:
            operation = await session.get(
                KnowledgeMutation, prepared.operation_id, with_for_update=True
            )
            version = await session.get(KnowledgeDocumentVersion, prepared.candidate_id)
            if (
                operation is None
                or version is None
                or operation.candidate_version_id != prepared.candidate_id
            ):
                raise KnowledgeRevisionConflict()
            version.artifact_manifest_sha256 = publication.sha256
            version.block_count = len(prepared.rows)
            version.chunk_count = sum(not row.deleted for row in prepared.rows)
            version.point_count = len(points)
            operation.result_json = {
                **(operation.result_json or {}),
                "verifiedCandidateId": str(prepared.candidate_id),
            }

    async def _embed(
        self, row: RevisionChunk, ids: ArtifactIds, assets: dict[str, Any]
    ) -> list[dict[str, Any]]:
        content = row.content.model_dump(exclude_none=True)
        text = "\n\n".join(
            str(content[key])
            for key in ("text", "html", "latex", "recognized_text", "caption", "footnotes")
            if content.get(key)
        )
        lexical = KnowledgeChunker(row.chunk_id).recursive_splitter.split_text(text) if text else []
        pieces: list[dict[str, Any]] = []
        for value in lexical:
            item = TextEmbeddingInput.from_content(value, attribution_id=row.chunk_id)
            dense = await self.integrations.text_embeddings.embed_documents((item,))
            sparse = await self.integrations.sparse_embeddings.embed_documents((item.content,))
            if (
                len(dense) != 1
                or len(sparse) != 1
                or dense[0].model != "text-embedding-3-small"
                or dense[0].dimensions != 1536
                or sparse[0].model != "Qdrant/bm25"
            ):
                raise ValueError("candidate text representation failed")
            pieces.append(
                {
                    "content": value,
                    "vectors": {
                        "text_dense": dense[0].values,
                        "text_sparse": {"indices": sparse[0].indices, "values": sparse[0].values},
                    },
                }
            )
        asset_ids = getattr(row.content, "asset_ids", ())
        if asset_ids:
            if len(asset_ids) != 1 or row.content.kind not in {
                "image",
                "chart",
                "table",
                "formula",
            }:
                raise ValueError("visual source was not qualified")
            asset = assets[str(asset_ids[0])]
            with self.store.open_verified(
                ArtifactReference(
                    ids, PurePosixPath(asset["relativePath"]), asset["sizeBytes"], asset["sha256"]
                )
            ) as source:
                data = source.read()
            media = asset["mediaType"]
            if media not in {"image/png", "image/jpeg", "image/webp"}:
                raise ValueError("visual media was not qualified")
            visual_input = MultimodalEmbeddingInput.from_asset(
                row.chunk_id,
                row.content.kind,
                data,
                cast(Literal["image/png", "image/jpeg", "image/webp"], media),
                text=text or None,
            )
            visual = await self.integrations.multimodal_embeddings.embed_assets((visual_input,))
            if (
                len(visual) != 1
                or visual[0].model != "google/gemini-embedding-2"
                or visual[0].dimensions != 768
            ):
                raise ValueError("candidate visual representation failed")
            if not pieces:
                pieces.append({"content": None, "vectors": {}})
            pieces[0]["vectors"]["multimodal_dense"] = visual[0].values
        if not pieces:
            raise ValueError("enabled content has no qualified representation")
        return pieces

    @staticmethod
    def _point(
        prepared: PreparedRevision,
        row: RevisionChunk,
        ordinal: int,
        text: str | None,
        vectors: dict[str, tuple[float, ...] | SparseVectorValues],
        assets: dict[str, Any],
    ) -> KnowledgePoint:
        asset_ids = getattr(row.content, "asset_ids", ())
        refs = tuple(assets[str(asset_id)]["relativePath"] for asset_id in asset_ids)
        hashes = tuple(assets[str(asset_id)]["sha256"] for asset_id in asset_ids)
        raw = row.content.model_dump(mode="json", exclude_none=True)
        projected, redactions = _safe_raw_projection(raw, covered_text=text or "")
        pages = tuple(link.page_index for link in row.source_links if link.page_index is not None)
        payload = KnowledgePayload(
            knowledge_base_id=prepared.base_id,
            document_id=prepared.document_id,
            version_id=prepared.candidate_id,
            source_kind=prepared.document.source_kind,
            point_kind=PointKind(row.content.kind),
            block_id=row.chunk_id,
            block_ids=(row.chunk_id,),
            chunk_id=row.chunk_id,
            chunk_ordinal=row.ordinal,
            reading_order=row.ordinal,
            page_index=pages[0] if pages else None,
            page_range=(min(pages), max(pages)) if pages else None,
            content=text,
            text_format={
                "code": TextFormat.CODE,
                "formula": TextFormat.LATEX,
                "table": TextFormat.HTML,
                "chart": TextFormat.HTML,
            }.get(row.content.kind, TextFormat.PLAIN),
            caption=(str(raw["caption"]),) if raw.get("caption") else (),
            footnote=(str(raw["footnotes"]),) if raw.get("footnotes") else (),
            source_filename=prepared.document.display_name,
            source_mime_type=prepared.source_version.source_mime_type,
            source_sha256=prepared.source_version.source_sha256,
            asset_refs=refs,
            asset_sha256=hashes,
            mineru_model=prepared.source_version.mineru_model,
            mineru_output_version=prepared.source_version.mineru_output_version,
            raw_block=projected,
            raw_block_sha256=command_hash(raw),
            raw_redactions=redactions,
            created_at=prepared.source_version.created_at,
        )
        return KnowledgePoint(
            uuid5(prepared.candidate_id, f"management:{row.chunk_id}:{ordinal}"), vectors, payload
        )

    async def _fail(self, operation_id: UUID, error: Exception) -> None:
        async with self.session_factory.begin() as session:
            operation = await session.get(KnowledgeMutation, operation_id, with_for_update=True)
            if operation is None or operation.state not in {"queued", "running"}:
                return
            operation.state = (
                "conflict" if isinstance(error, KnowledgeRevisionConflict) else "failed"
            )
            category = getattr(error, "category", KnowledgeErrorCategory.COVERAGE_INCOMPLETE)
            operation.error_category = (
                category.value
                if isinstance(category, KnowledgeErrorCategory)
                else KnowledgeErrorCategory.COVERAGE_INCOMPLETE.value
            )
            if operation.state == "conflict":
                operation.error_category = None
            command = KnowledgeChunkMutationCommand.model_validate(operation.command_json)
            ids = (
                (command.create.chunk_id,)
                if command.create
                else (command.patch.chunk_id,)
                if command.patch
                else tuple(item.chunk_id for item in command.targets)
            )
            garbage = list((operation.result_json or {}).get("garbageCandidateIds", []))
            if operation.candidate_version_id is not None:
                garbage.append(str(operation.candidate_version_id))
            operation.result_json = {
                **(operation.result_json or {}),
                "items": [
                    {
                        "target_id": str(item),
                        "state": "conflict" if operation.state == "conflict" else "failed",
                        "reason": "revision_conflict"
                        if operation.state == "conflict"
                        else operation.error_category,
                    }
                    for item in ids
                ],
                "garbageCandidateIds": list(dict.fromkeys(garbage)),
            }
        await self._cleanup(operation_id)

    async def _cleanup(self, operation_id: UUID) -> None:
        async with self.session_factory() as session:
            operation = await session.get(KnowledgeMutation, operation_id)
            if operation is None or operation.state not in {
                "applied",
                "partial",
                "failed",
                "conflict",
            }:
                return
            targets = tuple((operation.result_json or {}).get("garbageCandidateIds", ()))
            base_id, document_id = operation.knowledge_base_id, operation.document_id
        for value in targets:
            version_id = UUID(value)
            async with self.session_factory() as session:
                version = await session.get(KnowledgeDocumentVersion, version_id)
                document = await session.get(KnowledgeDocument, document_id)
                if (
                    version is None
                    or version.document_id != document_id
                    or document is None
                    or document.current_version_id == version_id
                    or version.publish_state
                    in {VersionPublishState.PUBLISHED, VersionPublishState.SUPERSEDED}
                ):
                    raise KnowledgeRevisionConflict()
            await self.integrations.vector_store.delete_version(base_id, document_id, version_id)
            self.store.delete_version_tree(ArtifactIds(base_id, document_id, version_id))
            async with self.session_factory.begin() as session:
                operation = await session.get(KnowledgeMutation, operation_id, with_for_update=True)
                version = await session.get(KnowledgeDocumentVersion, version_id)
                if operation is not None and version is not None:
                    version.publish_state = VersionPublishState.FAILED
                    operation.result_json = {
                        **(operation.result_json or {}),
                        "garbageCandidateIds": [
                            item
                            for item in (operation.result_json or {}).get("garbageCandidateIds", [])
                            if item != value
                        ],
                    }
