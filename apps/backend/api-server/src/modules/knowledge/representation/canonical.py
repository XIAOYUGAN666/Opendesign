"""Immutable canonical production; filesystem preparation precedes caller-owned SQL."""

from __future__ import annotations

import asyncio
import hashlib
from collections import defaultdict
from collections.abc import Sequence
from io import BytesIO
from pathlib import PurePosixPath
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.manifest import (
    ArtifactRecord,
    CanonicalBlockRecord,
    CanonicalManifest,
    GenerationArtifact,
    SourceInventory,
    SourceInventoryStatus,
    generation_artifact,
)
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactReference, ArtifactStore
from src.modules.knowledge.classification import classify_content
from src.modules.knowledge.enums import SourceKind
from src.modules.knowledge.ingestion.chunking.registry import ChunkingPlan, ChunkTemplateName
from src.modules.knowledge.ingestion.compilation.contracts import CompilationPlan
from src.modules.knowledge.ingestion.stages.enrich import EnrichmentPlan
from src.modules.knowledge.ingestion.stages.normalize import (
    AssetReference,
    NormalizedBlock,
    SemanticContent,
    TextFormat,
)
from src.modules.knowledge.models import (
    CanonicalBlock,
    CanonicalBrowseProjection,
    CanonicalRevision,
    KnowledgeBase,
    KnowledgeDocument,
    SourceRevision,
)
from src.modules.knowledge.representation.types import CanonicalBody
from src.modules.knowledge.retrieval.contracts import SourceLocation, UnknownLocation
from src.modules.knowledge.schemas import KnowledgeChunkContent, KnowledgePointKind


class BrowseBlock(BaseModel):
    ordinal: int
    kind: KnowledgePointKind
    enabled: bool


class CanonicalBrowseMetadata(BaseModel):
    inventory_status: SourceInventoryStatus
    blocks: tuple[BrowseBlock, ...]
    source_suffix: str
    published_template: ChunkTemplateName | None

    @classmethod
    def from_bodies(
        cls, manifest: CanonicalManifest, bodies: Sequence[CanonicalBody]
    ) -> CanonicalBrowseMetadata:
        return cls(
            inventory_status=manifest.inventory.status,
            source_suffix=PurePosixPath(manifest.source.relative_path).suffix,
            published_template=manifest.chunking.name if manifest.chunking else None,
            blocks=tuple(
                BrowseBlock(
                    ordinal=ordinal,
                    kind=classify_content(
                        body.block.type, output_format="normalized", subtype=body.block.sub_type
                    ).value,
                    enabled=body.enabled,
                )
                for ordinal, body in enumerate(bodies)
                if not body.deleted
            ),
        )


def _reference(record: GenerationArtifact) -> ArtifactReference:
    return ArtifactReference(
        ArtifactIds(record.knowledge_base_id, record.document_id, record.version_id),
        PurePosixPath(record.relative_path),
        record.size_bytes,
        record.sha256,
    )


def canonical_from_normalized(block: NormalizedBlock, *, location: SourceLocation) -> CanonicalBody:
    classify_content(block.type, output_format="normalized", subtype=block.sub_type)
    return CanonicalBody(
        block=block,
        location=location,
        revision=1,
        enabled=True,
        deleted=False,
        origin="parsed",
        source_semantic_sha256=block.semantic_content().sha256,
    )


def canonical_from_content(
    *,
    block_id: UUID,
    content: KnowledgeChunkContent,
    prior: CanonicalBody | None,
    enabled: bool,
    deleted: bool,
    revision: int,
    mutation_id: UUID,
    prior_canonical_revision_id: UUID | None = None,
    replacement_visual: AssetReference | None = None,
    declared_locations: tuple[SourceLocation, ...] | None = None,
    verified_asset_refs: tuple[AssetReference, ...] | None = None,
) -> CanonicalBody:
    """Apply typed semantic edits without rewriting provider provenance."""
    if prior is not None:
        if not isinstance(prior_canonical_revision_id, UUID):
            raise ValueError("canonical edit requires the prior owning revision")
        if prior.block.block_id != block_id:
            raise ValueError("canonical edit block identity mismatch")
        if classify_content(prior.block.type, output_format="normalized").value != content.kind:
            raise ValueError("canonical edit kind mismatch")
        block = prior.block
    else:
        if getattr(content, "asset_ids", ()) and verified_asset_refs is None:
            raise ValueError("manual visual assets require an existing canonical binding")
        block = NormalizedBlock(
            block_id=block_id,
            source_format="derived",
            source_pointer="manual",
            type={"text_chunk": "text", "auxiliary": getattr(content, "role", "footnote")}.get(
                content.kind, content.kind
            ),
            reading_order=0,
            raw_block={},
            raw_block_sha256=hashlib.sha256(b"{}").hexdigest(),
        )
    updates: dict[str, object] = {}
    if content.kind in {"table", "chart"}:
        updates.update(text=content.html, text_format=TextFormat.HTML)
    elif content.kind == "formula":
        updates.update(text=content.latex, text_format=TextFormat.LATEX)
    elif content.kind == "image":
        updates.update(text=content.recognized_text)
    else:
        updates.update(text=getattr(content, "text", None))
    if content.kind == "code":
        updates.update(language=content.language, text_format=TextFormat.CODE)
    if content.kind == "formula":
        updates["math_type"] = content.math_type
    if content.kind == "text_chunk":
        updates["structure"] = content.structure
    for public_field, normalized_field in (("caption", "captions"), ("footnotes", "footnotes")):
        if hasattr(content, public_field):
            value = getattr(content, public_field)
            updates[normalized_field] = (value,) if value is not None else ()
    # Public asset UUIDs are editing projections, never permission to relink raw assets.
    block = NormalizedBlock.model_validate(block.model_dump() | updates)
    if verified_asset_refs is not None:
        block = block.model_copy(update={"asset_refs": verified_asset_refs})
    elif replacement_visual is not None:
        block = block.model_copy(update={"asset_refs": (replacement_visual,)})
    if replacement_visual is not None and replacement_visual not in block.asset_refs:
        raise ValueError("replacement visual requires an authorized current asset binding")
    retained_visual = prior.replacement_visual if prior else None
    if (
        prior
        and block.semantic_content().sha256 != prior.block.semantic_content().sha256
        and replacement_visual is None
    ):
        # An old image remains provenance in the immutable artifact closure. It
        # must not remain a current asset binding after semantic replacement.
        block = block.model_copy(update={"asset_refs": ()})
        retained_visual = None
    if retained_visual is not None and retained_visual not in block.asset_refs:
        retained_visual = None
    if block.source_aggregate is not None and (
        prior is None or block.semantic_content().sha256 != prior.block.semantic_content().sha256
    ):
        block = block.model_copy(
            update={
                "fragment_semantics": "aggregate"
                if block.semantic_content().sha256 == block.source_aggregate.sha256
                else "local"
            }
        )
    elif block.fragment_semantics == "unresolved" and (block.text or block.asset_refs):
        block = block.model_copy(update={"fragment_semantics": "local"})
    return CanonicalBody(
        block=block,
        location=prior.location if prior else UnknownLocation(kind="unknown"),
        revision=revision,
        enabled=enabled,
        deleted=deleted,
        origin="edited" if prior else "manual",
        mutation_id=mutation_id,
        prior_block_id=prior.block.block_id if prior else None,
        prior_canonical_revision_id=prior_canonical_revision_id,
        source_semantic_sha256=prior.source_semantic_sha256 if prior else None,
        replacement_visual=replacement_visual
        if replacement_visual is not None
        else retained_visual,
        declared_locations=declared_locations
        if declared_locations is not None
        else prior.declared_locations
        if prior
        else (),
    )


def reconcile_canonical_bodies(bodies: tuple[CanonicalBody, ...]) -> tuple[CanonicalBody, ...]:
    """Apply fragment state once at the canonical producer/read semantic owner.

    Aggregate source content is retained as typed provenance, never reverse
    parsed or substring-subtracted. Only a complete unchanged group may restore
    that aggregate to current semantics; trusted independent fragments survive.
    """
    continuations: dict[UUID, list[CanonicalBody]] = defaultdict(list)
    for body in bodies:
        parent = body.block.parent_block_id
        if parent is not None and body.block.sub_type in {
            "cross_page_table_continuation",
            "cross_page_text_continuation",
        }:
            continuations[parent].append(body)
    result = []
    for body in bodies:
        block = body.block
        if block.source_aggregate is not None and block.fragment_semantics == "aggregate":
            children = continuations.get(block.block_id, [])
            complete = (
                body.enabled
                and not body.deleted
                and set(block.aggregate_member_ids) == {b.block.block_id for b in children}
                and all(
                    b.enabled
                    and not b.deleted
                    and b.source_semantic_sha256 == b.block.semantic_content().sha256
                    for b in children
                )
            )
            current = block.source_aggregate if complete else SemanticContent()
            block = block.model_copy(
                update={k: getattr(current, k) for k in SemanticContent.model_fields}
            )
            body = body.model_copy(update={"block": block})
        result.append(body)
    # Empty unresolved members have no independent semantic hash with which to
    # detect their owner's replacement. Their captured source-group dependency
    # therefore participates in fidelity, while genuinely local fragments keep
    # their own unchanged source pixels. Recompute rather than erase provenance
    # hashes, so restoration of the original group remains possible.
    superseded_members = {
        member
        for owner in result
        if owner.block.source_aggregate is not None
        and (owner.block.fragment_semantics != "aggregate" or owner.replacement_visual is not None)
        for member in owner.block.aggregate_unresolved_member_ids
    }
    return tuple(
        body.model_copy(
            update={"source_group_pixels_current": body.block.block_id not in superseded_members}
        )
        for body in result
    )


class CanonicalReader:
    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession] | None, store: ArtifactStore
    ) -> None:
        self._sessions = session_factory
        self._store = store

    async def load_source(self, canonical: CanonicalRevision) -> SourceRevision:
        """Return the source owner; its artifact root is explicit in the manifest."""
        if self._sessions is None:
            raise ValueError("canonical reader requires database session factory")
        async with self._sessions() as session:
            source = await session.get(SourceRevision, canonical.source_revision_id)
            if source is None or source.document_id != canonical.document_id:
                raise ValueError("canonical source ownership mismatch")
            return source

    def read_body(self, record: CanonicalBlockRecord) -> CanonicalBody:
        if record.body.relative_path != f"canonical/blocks/{record.block_id}.json":
            raise ValueError("canonical body address mismatch")
        if record.body.size_bytes > 8_000_000:
            raise ValueError("canonical body exceeds byte budget")
        with self._store.open_verified(_reference(record.body)) as source:
            data = source.read(8_000_001)
        if (
            len(data) != record.body.size_bytes
            or hashlib.sha256(data).hexdigest() != record.body.sha256
        ):
            raise ValueError("canonical body changed during read")
        body = CanonicalBody.model_validate_json(data)
        if body.to_bytes() != data:
            raise ValueError("canonical body encoding mismatch")
        if body.block.block_id != record.block_id or body.location != record.location:
            raise ValueError("canonical body metadata mismatch")
        return body

    def verify_materialized(self, manifest: CanonicalManifest) -> tuple[CanonicalBody, ...]:
        """Verify exact manifest bytes and all scoped references, not opaque JSON."""
        manifest = CanonicalManifest.model_validate(manifest.model_dump())
        ids = _reference(manifest.source).ids
        data, _ = self._store.read_manifest(
            ids, PurePosixPath("manifests/canonical.json"), manifest.sha256, max_bytes=8_000_000
        )
        if data != manifest.to_bytes():
            raise ValueError("canonical manifest encoding mismatch")
        body_paths = {record.body.relative_path for record in manifest.blocks}
        for asset in manifest.artifacts:
            if asset.relative_path in body_paths:
                continue  # read_body verifies the same reference and its decoded content.
            with self._store.open_verified(_reference(asset)) as source:
                # open_verified measures the whole file, even for large provenance assets.
                source.read(1)
        bodies = tuple(self.read_body(record) for record in manifest.blocks)
        if reconcile_canonical_bodies(bodies) != bodies:
            raise ValueError("canonical fragment effective semantics mismatch")
        by_id = {body.block.block_id: body for body in bodies}
        artifacts = {a.relative_path: a for a in manifest.artifacts}
        for body in bodies:
            refs = (
                *body.block.asset_refs,
                *(body.block.source_aggregate.asset_refs if body.block.source_aggregate else ()),
                *((body.replacement_visual,) if body.replacement_visual else ()),
            )
            for ref in refs:
                referenced_asset = artifacts.get(ref.relative_path)
                if referenced_asset is None or (
                    referenced_asset.sha256,
                    referenced_asset.size_bytes,
                ) != (ref.sha256, ref.size_bytes):
                    raise ValueError("canonical visual asset is unlisted or mismatched")
            ancestors: set[UUID] = set()
            node = body
            while node.block.parent_block_id is not None:
                parent = node.block.parent_block_id
                if parent in ancestors or parent not in by_id:
                    raise ValueError("canonical block parent cycle or missing parent")
                ancestors.add(parent)
                node = by_id[parent]
        return bodies

    async def load_read_manifest(self, canonical: CanonicalRevision) -> CanonicalManifest:
        """Verify the immutable manifest and rows. Readers verify each artifact they open."""
        if self._sessions is None:
            raise ValueError("canonical reader requires database session factory")
        async with self._sessions() as session:
            source = await session.get(SourceRevision, canonical.source_revision_id)
            if source is None or source.document_id != canonical.document_id:
                raise ValueError("canonical source ownership mismatch")
            ids = ArtifactIds(source.knowledge_base_id, source.document_id, canonical.id)
            data, _ = self._store.read_manifest(
                ids,
                PurePosixPath("manifests/canonical.json"),
                canonical.manifest_sha256,
                max_bytes=8_000_000,
            )
            manifest = CanonicalManifest.model_validate_json(data)
            if (
                manifest.canonical_revision_id != canonical.id
                or manifest.source_revision_id != source.id
                or manifest.parser_version != canonical.parser_version
                or manifest.normalizer_version != canonical.normalizer_version
                or manifest.parent_canonical_revision_id != canonical.parent_canonical_revision_id
                or manifest.mutation_id != canonical.mutation_id
                or manifest.source.document_id != source.document_id
                or manifest.source.knowledge_base_id != source.knowledge_base_id
                or manifest.source.relative_path != source.artifact_ref
                or (manifest.source.sha256, manifest.source.size_bytes)
                != (source.sha256, source.size_bytes)
            ):
                raise ValueError("canonical manifest identity mismatch")
            if data != manifest.to_bytes():
                raise ValueError("canonical manifest encoding mismatch")
            rows = (
                await session.scalars(
                    select(CanonicalBlock).where(
                        CanonicalBlock.canonical_revision_id == canonical.id
                    )
                )
            ).all()
            _verify_rows(rows, manifest)
            return manifest

    async def load_manifest(self, canonical: CanonicalRevision) -> CanonicalManifest:
        """Verify the entire artifact closure and provenance for publication and revisions."""
        manifest = await self.load_read_manifest(canonical)
        bodies = await asyncio.to_thread(self.verify_materialized, manifest)
        assert self._sessions is not None
        async with self._sessions() as session:
            await _verify_provenance(session, manifest, bodies)
        return manifest

    async def load_browse_metadata(
        self, session: AsyncSession, canonical: CanonicalRevision
    ) -> CanonicalBrowseMetadata:
        projection = await session.get(CanonicalBrowseProjection, canonical.id)
        if projection is not None and "published_template" in projection.payload:
            return CanonicalBrowseMetadata.model_validate(projection.payload)

        # Populate the projection for revisions published before it was introduced.
        manifest = await self.load_read_manifest(canonical)
        if projection is None:
            bodies = await asyncio.to_thread(
                lambda: tuple(self.read_body(record) for record in manifest.blocks)
            )
            metadata = CanonicalBrowseMetadata.from_bodies(manifest, bodies)
        else:
            metadata = CanonicalBrowseMetadata.model_validate(
                {
                    **projection.payload,
                    "source_suffix": PurePosixPath(manifest.source.relative_path).suffix,
                    "published_template": manifest.chunking.name if manifest.chunking else None,
                }
            )
        payload = metadata.model_dump(mode="json")
        assert self._sessions is not None
        async with self._sessions.begin() as projection_session:
            await projection_session.execute(
                insert(CanonicalBrowseProjection)
                .values(
                    canonical_revision_id=canonical.id,
                    payload=payload,
                )
                .on_conflict_do_update(
                    index_elements=[CanonicalBrowseProjection.canonical_revision_id],
                    set_={"payload": payload},
                )
            )
        return metadata


def _verify_rows(rows: Sequence[CanonicalBlock], manifest: CanonicalManifest) -> None:
    expected = {
        r.block_id: (r.body.relative_path, r.body.sha256, r.location.model_dump(mode="json"))
        for r in manifest.blocks
    }
    actual = {r.block_id: (r.artifact_ref, r.content_sha256, r.source_location_json) for r in rows}
    if actual != expected:
        raise ValueError("canonical metadata projection mismatch")


async def _verify_provenance(
    session: AsyncSession, manifest: CanonicalManifest, bodies: tuple[CanonicalBody, ...]
) -> None:
    ancestors: set[UUID] = set()
    parent_id = manifest.parent_canonical_revision_id
    while parent_id is not None:
        if parent_id in ancestors or len(ancestors) >= 10_000:
            raise ValueError("canonical parent cycle or lineage limit")
        parent = await session.get(CanonicalRevision, parent_id)
        if parent is None or parent.document_id != manifest.source.document_id:
            raise ValueError("canonical parent ownership mismatch")
        ancestors.add(parent_id)
        parent_id = parent.parent_canonical_revision_id
    provenance: set[tuple[UUID, UUID]] = set()
    for body in bodies:
        if body.prior_canonical_revision_id is None:
            continue
        if body.prior_canonical_revision_id not in ancestors or body.prior_block_id is None:
            raise ValueError("canonical prior body ownership mismatch")
        provenance.add((body.prior_canonical_revision_id, body.prior_block_id))
    pairs = sorted(provenance)
    for start in range(0, len(pairs), 500):
        batch = pairs[start : start + 500]
        rows = (
            await session.execute(
                select(CanonicalBlock.canonical_revision_id, CanonicalBlock.block_id).where(
                    tuple_(CanonicalBlock.canonical_revision_id, CanonicalBlock.block_id).in_(batch)
                )
            )
        ).all()
        if {tuple(row) for row in rows} != set(batch):
            raise ValueError("canonical prior body is unavailable")


class CanonicalWriter:
    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession] | None, store: ArtifactStore
    ) -> None:
        self._sessions = session_factory
        self._store = store
        self._reader = CanonicalReader(session_factory, store)

    async def register_source(
        self,
        session: AsyncSession,
        *,
        source_revision_id: UUID,
        ids: ArtifactIds,
        source: ArtifactRecord,
        media_type: str,
        source_kind: SourceKind,
    ) -> SourceRevision:
        if (
            not media_type
            or len(media_type) > 255
            or source.size_bytes <= 0
            or source.relative_path.parts[0] != "source"
        ):
            raise ValueError("invalid immutable source metadata")
        with self._store.open_verified(self._store.reference(ids, source)) as stream:
            stream.read(1)
        await self._lock_document(session, ids.knowledge_base_id, ids.document_id)
        row = await session.scalar(
            select(SourceRevision)
            .where(
                SourceRevision.document_id == ids.document_id,
                SourceRevision.sha256 == source.sha256,
            )
            .with_for_update()
        )
        by_id = await session.get(SourceRevision, source_revision_id)
        if by_id is not None and (row is None or by_id.id != row.id):
            raise ValueError("source identity already bound")
        if row is not None:
            if (
                row.knowledge_base_id != ids.knowledge_base_id
                or row.size_bytes != source.size_bytes
                or row.source_mime_type != media_type
                or row.source_kind != source_kind.value
            ):
                raise ValueError("source identity measurement mismatch")
            return row
        row = SourceRevision(
            id=source_revision_id,
            knowledge_base_id=ids.knowledge_base_id,
            document_id=ids.document_id,
            sha256=source.sha256,
            size_bytes=source.size_bytes,
            artifact_ref=str(source.relative_path),
            source_mime_type=media_type,
            source_kind=source_kind.value,
        )
        session.add(row)
        await session.flush()
        return row

    async def _lock_document(self, session: AsyncSession, base_id: UUID, document_id: UUID) -> None:
        base = await session.scalar(
            select(KnowledgeBase).where(KnowledgeBase.id == base_id).with_for_update()
        )
        document = await session.scalar(
            select(KnowledgeDocument)
            .where(
                KnowledgeDocument.id == document_id, KnowledgeDocument.knowledge_base_id == base_id
            )
            .with_for_update()
        )
        if (
            base is None
            or document is None
            or base.state != "active"
            or document.state in {"deleting", "delete_failed", "deleted"}
        ):
            raise ValueError("canonical document unavailable")

    def materialize(
        self,
        *,
        operation_id: UUID,
        canonical_revision_id: UUID,
        source_revision_id: UUID,
        source_reference: ArtifactReference,
        parser_version: str,
        normalizer_version: str,
        inventory: SourceInventory,
        blocks: tuple[CanonicalBody, ...],
        assets: tuple[ArtifactReference, ...],
        parent_canonical_revision_id: UUID | None = None,
        current_mutation_id: UUID | None = None,
        chunking: ChunkingPlan | None = None,
        enrichment: EnrichmentPlan | None = None,
        compilation: CompilationPlan | None = None,
    ) -> CanonicalManifest:
        """Prepare immutable files only. Operation checkpoint remains the caller's state."""
        ids = ArtifactIds(
            source_reference.ids.knowledge_base_id,
            source_reference.ids.document_id,
            canonical_revision_id,
        )
        records: list[GenerationArtifact] = []
        recorded: set[GenerationArtifact] = set()
        for reference in (source_reference, *assets):
            if (reference.ids.knowledge_base_id, reference.ids.document_id) != (
                ids.knowledge_base_id,
                ids.document_id,
            ):
                raise ValueError("canonical input artifact scope mismatch")
            if reference.relative_path.parts[0] not in {"source", "mineru", "derived"}:
                raise ValueError("canonical input artifact role mismatch")
            with self._store.open_verified(reference) as stream:
                record = self._store.write_immutable(ids, reference.relative_path, stream)
            if (record.sha256, record.size_bytes) != (reference.sha256, reference.size_bytes):
                raise ValueError("canonical input changed during copy")
            measured = generation_artifact(self._store.reference(ids, record))
            if measured not in recorded:
                records.append(measured)
                recorded.add(measured)
        body_records = []
        blocks = reconcile_canonical_bodies(blocks)
        for body in blocks:
            record = self._store.write_immutable(
                ids,
                PurePosixPath(f"canonical/blocks/{body.block.block_id}.json"),
                BytesIO(body.to_bytes()),
            )
            measured = generation_artifact(self._store.reference(ids, record))
            records.append(measured)
            body_records.append(
                CanonicalBlockRecord(
                    block_id=body.block.block_id, location=body.location, body=measured
                )
            )
        manifest = CanonicalManifest(
            canonical_revision_id=canonical_revision_id,
            source_revision_id=source_revision_id,
            parser_version=parser_version,
            normalizer_version=normalizer_version,
            chunking=chunking,
            enrichment=enrichment,
            compilation=compilation,
            parent_canonical_revision_id=parent_canonical_revision_id,
            mutation_id=current_mutation_id,
            source=records[0],
            inventory=inventory,
            blocks=tuple(body_records),
            artifacts=tuple(sorted(records, key=lambda r: r.relative_path)),
        )
        self._store.write_immutable(
            ids, PurePosixPath("manifests/canonical.json"), BytesIO(manifest.to_bytes())
        )
        self._reader.verify_materialized(manifest)
        return manifest

    async def persist(
        self, session: AsyncSession, *, manifest: CanonicalManifest
    ) -> CanonicalRevision:
        """Flush all canonical metadata in the caller's transaction; never commit."""
        bodies = self._reader.verify_materialized(manifest)
        await self._lock_document(
            session, manifest.source.knowledge_base_id, manifest.source.document_id
        )
        source = await session.scalar(
            select(SourceRevision)
            .where(SourceRevision.id == manifest.source_revision_id)
            .with_for_update()
        )
        if source is None or (
            source.knowledge_base_id,
            source.document_id,
            source.sha256,
            source.size_bytes,
            source.artifact_ref,
        ) != (
            manifest.source.knowledge_base_id,
            manifest.source.document_id,
            manifest.source.sha256,
            manifest.source.size_bytes,
            manifest.source.relative_path,
        ):
            raise ValueError("canonical source measurement mismatch")
        if manifest.parent_canonical_revision_id is not None:
            parent = await session.get(CanonicalRevision, manifest.parent_canonical_revision_id)
            if parent is None or parent.document_id != source.document_id:
                raise ValueError("canonical parent ownership mismatch")
        await _verify_provenance(session, manifest, bodies)
        existing = await session.scalar(
            select(CanonicalRevision)
            .where(CanonicalRevision.id == manifest.canonical_revision_id)
            .with_for_update()
        )
        if existing is not None:
            if (
                existing.source_revision_id != source.id
                or existing.document_id != source.document_id
                or existing.manifest_sha256 != manifest.sha256
                or existing.parser_version != manifest.parser_version
                or existing.normalizer_version != manifest.normalizer_version
                or existing.parent_canonical_revision_id != manifest.parent_canonical_revision_id
                or existing.mutation_id != manifest.mutation_id
            ):
                raise ValueError("canonical identity already bound")
            rows = (
                await session.scalars(
                    select(CanonicalBlock).where(
                        CanonicalBlock.canonical_revision_id == existing.id
                    )
                )
            ).all()
            _verify_rows(rows, manifest)
            return existing
        canonical = CanonicalRevision(
            id=manifest.canonical_revision_id,
            document_id=source.document_id,
            source_revision_id=source.id,
            parser_version=manifest.parser_version,
            normalizer_version=manifest.normalizer_version,
            manifest_sha256=manifest.sha256,
            parent_canonical_revision_id=manifest.parent_canonical_revision_id,
            mutation_id=manifest.mutation_id,
        )
        session.add(canonical)
        await session.flush()
        session.add(
            CanonicalBrowseProjection(
                canonical_revision_id=canonical.id,
                payload=CanonicalBrowseMetadata.from_bodies(manifest, bodies).model_dump(
                    mode="json"
                ),
            )
        )
        session.add_all(
            [
                CanonicalBlock(
                    canonical_revision_id=canonical.id,
                    block_id=record.block_id,
                    artifact_ref=record.body.relative_path,
                    content_sha256=record.body.sha256,
                    source_location_json=record.location.model_dump(mode="json"),
                )
                for record in manifest.blocks
            ]
        )
        await session.flush()
        return canonical

    async def write(
        self,
        *,
        operation_id: UUID,
        canonical_revision_id: UUID,
        source_revision_id: UUID,
        source_reference: ArtifactReference,
        parser_version: str,
        normalizer_version: str,
        inventory: SourceInventory,
        blocks: tuple[CanonicalBody, ...],
        assets: tuple[ArtifactReference, ...],
        parent_canonical_revision_id: UUID | None = None,
        current_mutation_id: UUID | None = None,
    ) -> CanonicalRevision:
        manifest = self.materialize(
            operation_id=operation_id,
            canonical_revision_id=canonical_revision_id,
            source_revision_id=source_revision_id,
            source_reference=source_reference,
            parser_version=parser_version,
            normalizer_version=normalizer_version,
            inventory=inventory,
            blocks=blocks,
            assets=assets,
            parent_canonical_revision_id=parent_canonical_revision_id,
            current_mutation_id=current_mutation_id,
        )
        if self._sessions is None:
            raise ValueError("canonical writer requires database session factory")
        async with self._sessions() as session, session.begin():
            return await self.persist(session, manifest=manifest)
