"""Exact access to canonical evidence within an API-owned research snapshot."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal
from uuid import UUID

from lxml import etree, html  # type: ignore[import-untyped]
from openpyxl.utils.cell import range_boundaries  # type: ignore[import-untyped]
from pydantic import JsonValue
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.manifest import (
    CanonicalManifest,
    GenerationArtifact,
    GenerationManifest,
)
from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactReference,
    ArtifactStore,
    ArtifactStoreError,
)
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.ingestion.compilation import CompilationKind
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk
from src.modules.knowledge.models import (
    CanonicalRevision,
    IndexGeneration,
    KnowledgeBase,
    KnowledgeDocument,
)
from src.modules.knowledge.representation.builder import (
    read_compilation,
    read_representation_metadata,
)
from src.modules.knowledge.representation.canonical import CanonicalReader
from src.modules.knowledge.representation.types import CanonicalBody, RepresentationManifest
from src.modules.knowledge.research import ResearchContext, ResearchMember
from src.modules.knowledge.retrieval.contracts import (
    EvidenceLocator,
    ImageLocation,
    PageLocation,
    SheetLocation,
    SlideLocation,
    SourceLocation,
    WebLocation,
)
from src.modules.knowledge.retrieval.profile import canonical_json_bytes
from src.modules.knowledge.retrieval.read_contracts import (
    BrowseBase,
    BrowseBlock,
    BrowseDocument,
    BrowseEntry,
    BrowseRequest,
    BrowseResult,
    BrowseTableRow,
    ChunkAddress,
    ChunkReadItem,
    ChunkReadRequest,
    ChunkReadResult,
    ChunkReadTarget,
    ChunkTableSpan,
    DocumentArtifactRecord,
    DocumentArtifactsPage,
    DocumentArtifactsRequest,
    EvidenceBlock,
    EvidenceKind,
    EvidenceReadTarget,
    LocationReadTarget,
    OriginalChunkView,
    PrintedPageReadTarget,
    ReadItem,
    ReadRequest,
    ReadResult,
    ReadTarget,
    VisualEvidenceReference,
)

_MAX_QUERY_IMAGE_BYTES = 8 * 1024 * 1024


def document_compilation_page(
    store: ArtifactStore,
    manifest: RepresentationManifest,
    *,
    kind: CompilationKind | None,
    offset: int,
    limit: int,
    record_ids: tuple[UUID, ...] = (),
) -> DocumentArtifactsPage:
    if manifest.compilation is None:
        return DocumentArtifactsPage(kinds=(), items=())
    products = read_compilation(store, manifest.compilation)
    keys = frozenset(record_ids)
    records = tuple(
        DocumentArtifactRecord(kind=product.template.kind, record=record)
        for product in products
        if kind is None or kind == product.template.kind
        for record in product.records
        if not keys or record.id in keys
    )
    page = records[offset : offset + limit]
    return DocumentArtifactsPage(
        kinds=tuple(product.template.kind for product in products),
        items=page,
        next_offset=offset + len(page) if offset + len(page) < len(records) else None,
    )


@dataclass(frozen=True, slots=True)
class DocumentEvidence:
    manifest: CanonicalManifest
    bodies: tuple[CanonicalBody, ...]
    name: str | None = None

    def locator(self, body: CanonicalBody) -> EvidenceLocator:
        return EvidenceLocator(
            canonical_revision_id=self.manifest.canonical_revision_id,
            block_id=body.block.block_id,
            location=body.location,
        )


def evidence_kind(body: CanonicalBody) -> EvidenceKind:
    match body.block.type.casefold():
        case "image" | "figure" | "picture":
            return "image"
        case "chart":
            return "chart"
        case "table":
            return "table"
        case "formula" | "equation" | "interline_equation" | "inline_equation":
            return "formula"
        case "code" | "algorithm":
            return "code"
        case "discarded" | "auxiliary":
            return "auxiliary"
        case _:
            return "text"


def chunk_table_spans(
    content: str, start: int, end: int, tables: Iterable[tuple[EvidenceLocator, str]]
) -> tuple[ChunkTableSpan, ...]:
    """Locate canonical table text verbatim before projecting the requested range."""
    spans = []
    for locator, raw in tables:
        text = raw.strip()
        if not text:
            continue
        position = content.find(text)
        if position < 0 or content.find(text, position + 1) >= 0:
            continue
        left, right = max(start, position), min(end, position + len(text))
        if left < right:
            spans.append(ChunkTableSpan(locator=locator, start=left - start, end=right - start))
    return tuple(spans)


class KnowledgeReader:
    def __init__(
        self, sessions: async_sessionmaker[AsyncSession], store: ArtifactStore, cursor_key: bytes
    ) -> None:
        self._sessions = sessions
        self._store = store
        self._canonical = CanonicalReader(sessions, store)
        self._cursor_key = hashlib.sha256(b"knowledge-browse-v1\0" + cursor_key).digest()

    def _read_artifact(self, receipt: GenerationArtifact, *, limit: int) -> bytes:
        if not 1 <= receipt.size_bytes <= limit:
            raise ArtifactStoreError("artifact exceeds read budget")
        ids = ArtifactIds(receipt.knowledge_base_id, receipt.document_id, receipt.version_id)
        reference = ArtifactReference(
            ids, PurePosixPath(receipt.relative_path), receipt.size_bytes, receipt.sha256
        )
        with self._store.open_verified(reference) as stream:
            data = stream.read(receipt.size_bytes + 1)
        if len(data) != receipt.size_bytes or hashlib.sha256(data).hexdigest() != receipt.sha256:
            raise ArtifactStoreError("artifact changed during read")
        return data

    def read_verified_png(self, receipt: GenerationArtifact) -> bytes:
        data = self._read_artifact(receipt, limit=_MAX_QUERY_IMAGE_BYTES)
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ArtifactStoreError("visual bytes mismatch")
        return data

    async def load_document(
        self,
        member: ResearchMember,
        *,
        block_ids: frozenset[UUID] | None = None,
        location: SourceLocation | None = None,
        include_relations: bool = False,
        include_title: bool = False,
    ) -> DocumentEvidence:
        async with self._sessions() as session:
            row = await session.get(CanonicalRevision, member.canonical_revision_id)
            if row is None or (row.document_id, row.source_revision_id) != (
                member.document_id,
                member.source_revision_id,
            ):
                raise ValueError("canonical identity mismatch")
            manifest = await self._canonical.load_read_manifest(row)
            name = (
                await session.scalar(
                    select(KnowledgeDocument.display_name).where(
                        KnowledgeDocument.id == member.document_id
                    )
                )
                if include_title
                else None
            )
            # Only parsed first revisions have no extra user-declared locations.
            filter_location = location if row.parent_canonical_revision_id is None else None
        if manifest.source.knowledge_base_id != member.knowledge_base_id:
            raise ValueError("canonical scope mismatch")

        def read_selected() -> tuple[CanonicalBody, ...]:
            selected = tuple(
                self._canonical.read_body(block)
                for block in manifest.blocks
                if (block_ids is None or block.block_id in block_ids)
                and (filter_location is None or matches_location(filter_location, block.location))
            )
            if block_ids is None or not include_relations:
                return selected
            neighbors = {
                key
                for body in selected
                for key in (
                    body.block.parent_block_id,
                    body.block.previous_block_id,
                    body.block.next_block_id,
                )
                if key is not None and key not in block_ids
            }
            return (
                *selected,
                *(
                    self._canonical.read_body(block)
                    for block in manifest.blocks
                    if block.block_id in neighbors
                ),
            )

        bodies = await asyncio.to_thread(read_selected)
        return DocumentEvidence(
            manifest,
            tuple(
                sorted(
                    (body for body in bodies if body.enabled and not body.deleted),
                    key=lambda body: (body.block.reading_order, body.block.block_id),
                )
            ),
            name,
        )

    async def load_representations(
        self, member: ResearchMember, context: ResearchContext
    ) -> RepresentationManifest:
        if context.generation_id is None:
            raise ValueError("missing generation")
        async with self._sessions() as session:
            row = await session.get(IndexGeneration, context.generation_id)
            if row is None or row.manifest_sha256 != context.generation_sha256:
                raise ValueError("generation identity mismatch")
            generation = GenerationManifest.model_validate(row.manifest_json)
        if generation.sha256 != context.generation_sha256:
            raise ValueError("generation manifest mismatch")
        relative = f"representations/{generation.profile.sha256}/manifest.json"
        receipt = next(
            (
                ref
                for ref in generation.asset_refs
                if (ref.knowledge_base_id, ref.document_id, ref.version_id, ref.relative_path)
                == (
                    member.knowledge_base_id,
                    member.document_id,
                    member.canonical_revision_id,
                    relative,
                )
            ),
            None,
        )
        if receipt is None:
            raise ValueError("unbound representation manifest")
        data = await asyncio.to_thread(self._read_artifact, receipt, limit=8_000_000)
        result = await asyncio.to_thread(read_representation_metadata, data)
        if (
            result.profile != generation.profile
            or result.canonical_revision_id != member.canonical_revision_id
            or result.source_revision_id != member.source_revision_id
            or not set(result.artifacts).issubset(generation.asset_refs)
        ):
            raise ValueError("representation ownership mismatch")
        return result

    @staticmethod
    def _published_member(
        context: ResearchContext,
        canonical_id: UUID,
        source_id: UUID,
    ) -> ResearchMember | None:
        return next(
            (
                member
                for member in context.members
                if member.canonical_revision_id == canonical_id
                and member.source_revision_id == source_id
                and member.metadata_revision is not None
            ),
            None,
        )

    async def document_artifacts(
        self,
        request: DocumentArtifactsRequest,
        context: ResearchContext,
    ) -> DocumentArtifactsPage:
        member = self._published_member(
            context, request.canonical_revision_id, request.source_revision_id
        )
        if member is None:
            raise KnowledgeSearchFailure("artifact_unavailable")
        try:
            representation = await self.load_representations(member, context)
            return await asyncio.to_thread(
                document_compilation_page,
                self._store,
                representation,
                kind=request.kind,
                offset=request.offset,
                limit=request.limit,
                record_ids=request.record_ids,
            )
        except (ArtifactStoreError, OSError, ValueError):
            raise KnowledgeSearchFailure("artifact_unavailable") from None

    async def read_chunks(
        self,
        request: ChunkReadRequest,
        context: ResearchContext,
    ) -> ChunkReadResult:
        items: dict[int, ChunkReadItem] = {}
        grouped: dict[tuple[UUID, UUID], list[tuple[int, ChunkReadTarget]]] = {}
        for index, target in enumerate(request.targets):
            grouped.setdefault(
                (target.canonical_revision_id, target.source_revision_id), []
            ).append((index, target))
            items[index] = ChunkReadItem(
                address=ChunkAddress(
                    canonical_revision_id=target.canonical_revision_id,
                    source_revision_id=target.source_revision_id,
                    chunk_id=target.chunk_id,
                )
            )
        for (canonical, source), targets in grouped.items():
            member = self._published_member(context, canonical, source)
            if member is None:
                continue
            try:
                representation = await self.load_representations(member, context)
                if representation.chunk_content is None:
                    continue
                requested = {target.chunk_id for _, target in targets}
                rows = await asyncio.to_thread(
                    self._selected_chunks,
                    representation.chunk_content,
                    requested,
                    request.neighbors,
                )
                block_ids = frozenset(
                    identifier for chunk in rows.values() for identifier in chunk.block_ids
                )
                document = await self.load_document(member, block_ids=block_ids, include_title=True)
                bodies = {body.block.block_id: body for body in document.bodies}
                for index, target in targets:
                    chunk = rows.get(target.chunk_id)
                    if chunk is None:
                        continue
                    view = self._chunk_view(
                        member,
                        chunk,
                        bodies,
                        representation,
                        target,
                        request.visuals,
                        name=document.name,
                    )
                    near: tuple[OriginalChunkView | None, ...] = ()
                    if request.neighbors and view is not None:
                        neighbors = [
                            rows[item]
                            for item in (chunk.previous_chunk_id, chunk.next_chunk_id)
                            if item is not None and item in rows
                        ]
                        near = tuple(
                            self._chunk_view(
                                member, row, bodies, representation, name=document.name
                            )
                            for row in neighbors
                        )
                    items[index] = items[index].model_copy(
                        update={
                            "primary": view,
                            "neighbors": tuple(item for item in near if item is not None),
                        }
                    )
            except (ArtifactStoreError, OSError, ValueError):
                raise KnowledgeSearchFailure("artifact_unavailable") from None
        return ChunkReadResult(items=tuple(items.values()))

    def _selected_chunks(
        self,
        receipt: GenerationArtifact,
        requested: set[UUID],
        neighbors: bool,
    ) -> dict[UUID, KnowledgeChunk]:
        ids = ArtifactIds(receipt.knowledge_base_id, receipt.document_id, receipt.version_id)
        reference = ArtifactReference(
            ids, PurePosixPath(receipt.relative_path), receipt.size_bytes, receipt.sha256
        )
        selected: dict[UUID, KnowledgeChunk] = {}
        following: UUID | None = None
        previous: KnowledgeChunk | None = None
        with self._store.open_verified(reference) as stream:
            for line in stream:
                chunk = KnowledgeChunk.model_validate_json(line)
                if chunk.chunk_id == following:
                    selected[chunk.chunk_id] = chunk
                    following = None
                if chunk.chunk_id in requested:
                    selected[chunk.chunk_id] = chunk
                    requested.remove(chunk.chunk_id)
                    if neighbors:
                        if previous is not None and previous.chunk_id == chunk.previous_chunk_id:
                            selected[previous.chunk_id] = previous
                        following = chunk.next_chunk_id
                previous = chunk
                if not requested and following is None:
                    break
        return selected

    @staticmethod
    def _chunk_view(
        member: ResearchMember,
        chunk: KnowledgeChunk,
        bodies: dict[UUID, CanonicalBody],
        representation: RepresentationManifest,
        target: ChunkReadTarget | None = None,
        visuals: bool = False,
        *,
        name: str | None = None,
    ) -> OriginalChunkView | None:
        start = target.start if target else 0
        if start > len(chunk.content):
            return None
        requested_end = target.end if target and target.end is not None else len(chunk.content)
        if requested_end > len(chunk.content):
            return None
        if (
            target
            and target.quote is not None
            and target.quote != chunk.content[start:requested_end]
        ):
            return None
        end = min(requested_end, start + 16_000)
        picked = tuple(bodies[key] for key in chunk.block_ids if key in bodies)
        source_bodies = tuple(
            body
            for body in picked
            if body.origin == "parsed" or body.origin == "edited" and body.source_pixels_current
        )
        locators = tuple(
            EvidenceLocator(
                canonical_revision_id=member.canonical_revision_id,
                block_id=body.block.block_id,
                location=body.location,
            )
            for body in source_bodies
        )
        by_id = {locator.block_id: locator for locator in locators}
        media_ids = {
            body.block.block_id
            for body in source_bodies
            if evidence_kind(body) in {"table", "image", "chart", "formula"}
        }
        regions = []
        pages = []
        if visuals and media_ids:
            captionless_figures = {
                body.block.block_id
                for body in source_bodies
                if (
                    evidence_kind(body) in {"image", "chart"}
                    and body.location.kind == "page"
                    and not body.block.captions
                )
            }
            for unit in representation.units:
                if not 0 < unit.content_reference.size_bytes <= _MAX_QUERY_IMAGE_BYTES:
                    continue
                if unit.representation_kind == "region_visual" and unit.entity_id in media_ids:
                    regions.append(unit)
                elif (
                    unit.representation_kind == "page_visual"
                    and not captionless_figures.isdisjoint(unit.canonical_block_ids)
                ):
                    # The PDF can show a caption omitted from the parsed image crop.
                    pages.append(unit)
        images = tuple(
            VisualEvidenceReference(
                canonical_revision_id=member.canonical_revision_id,
                representation_id=unit.representation_id,
                location=unit.location,
                mime_type="image/png",
                sha256=unit.content_reference.sha256,
                size_bytes=unit.content_reference.size_bytes,
            )
            for unit in (*regions, *pages)[:8]
        )
        return OriginalChunkView(
            canonical_revision_id=member.canonical_revision_id,
            source_revision_id=member.source_revision_id,
            chunk_id=chunk.chunk_id,
            knowledge_base_id=member.knowledge_base_id,
            document_id=member.document_id,
            document_name=name,
            text=chunk.content[start:end],
            text_format=chunk.text_format,
            start=start,
            end=end,
            next_text_offset=end if end < requested_end else None,
            original=bool(locators) and len(source_bodies) == len(chunk.block_ids),
            locators=locators,
            source_locations=chunk.source_locations,
            table_spans=chunk_table_spans(
                chunk.content,
                start,
                end,
                (
                    (by_id[body.block.block_id], body.block.text)
                    for body in source_bodies
                    if body.block.text and evidence_kind(body) == "table"
                ),
            ),
            visual_targets=tuple(
                locator for key, locator in by_id.items() if visuals and key in media_ids
            ),
            visuals=images,
        )

    async def read(self, request: ReadRequest, context: ResearchContext) -> ReadResult:
        by_document = {member.document_id: member for member in context.members}
        by_canonical = {member.canonical_revision_id: member for member in context.members}
        documents: dict[UUID, DocumentEvidence] = {}
        exact_ids: dict[UUID, set[UUID]] = {}
        broad_documents = set()
        for target in request.targets:
            if isinstance(target, EvidenceReadTarget):
                exact_ids.setdefault(target.locator.canonical_revision_id, set()).add(
                    target.locator.block_id
                )
            else:
                broad_documents.add(target.document_id)
        representations: dict[UUID, RepresentationManifest] = {}
        items = []
        blocks_remaining = 32
        for target in request.targets:
            if blocks_remaining == 0:
                items.append(
                    ReadItem(status="budget_exhausted", gaps=("request_block_budget_exhausted",))
                )
                continue
            member = (
                by_canonical.get(target.locator.canonical_revision_id)
                if isinstance(target, EvidenceReadTarget)
                else by_document.get(target.document_id)
            )
            if member is None:
                items.append(ReadItem(status="unavailable"))
                continue
            try:
                if member.document_id not in documents:
                    documents[member.document_id] = await self.load_document(
                        member,
                        block_ids=None
                        if member.document_id in broad_documents
                        else frozenset(exact_ids[member.canonical_revision_id]),
                        include_relations=request.include_relations,
                    )
                document = documents[member.document_id]
                representation = None
                if request.include_visual or isinstance(target, PrintedPageReadTarget):
                    if member.document_id not in representations:
                        try:
                            representations[member.document_id] = await self.load_representations(
                                member, context
                            )
                        except (ArtifactStoreError, OSError, ValueError):
                            pass
                    representation = representations.get(member.document_id)
                item = self._read_target(
                    request,
                    target,
                    document,
                    representation,
                    block_limit=min(request.blocks_per_target, blocks_remaining),
                )
                blocks_remaining -= len(item.blocks)
                items.append(item)
            except (ArtifactStoreError, OSError, ValueError):
                items.append(ReadItem(status="unavailable", gaps=("evidence_unavailable",)))
        return ReadResult(items=tuple(items))

    async def read_visual(self, visual: VisualEvidenceReference, context: ResearchContext) -> bytes:
        member = next(
            (
                member
                for member in context.members
                if member.canonical_revision_id == visual.canonical_revision_id
            ),
            None,
        )
        if member is None or visual.size_bytes > _MAX_QUERY_IMAGE_BYTES:
            raise KnowledgeSearchFailure("invalid_visual_asset")
        try:
            representation = await self.load_representations(member, context)
            unit = next(
                (
                    unit
                    for unit in representation.units
                    if unit.representation_id == visual.representation_id
                    and unit.representation_kind in {"page_visual", "region_visual"}
                ),
                None,
            )
            if unit is None or unit.location != visual.location:
                raise ValueError("visual identity mismatch")
            ref = unit.content_reference
            if (ref.sha256, ref.size_bytes) != (visual.sha256, visual.size_bytes):
                raise ValueError("visual receipt mismatch")
            return await asyncio.to_thread(self.read_verified_png, ref)
        except (ArtifactStoreError, OSError, ValueError):
            raise KnowledgeSearchFailure("invalid_visual_asset") from None

    @staticmethod
    def _read_target(
        request: ReadRequest,
        target: ReadTarget,
        document: DocumentEvidence,
        representation: RepresentationManifest | None,
        *,
        block_limit: int,
    ) -> ReadItem:
        location: SourceLocation
        if isinstance(target, EvidenceReadTarget):
            location = target.locator.location
            bodies = tuple(
                body for body in document.bodies if document.locator(body) == target.locator
            )
        else:
            if isinstance(target, LocationReadTarget):
                location = target.location
            else:
                assert isinstance(target, PrintedPageReadTarget)
                locations = [body.location for body in document.bodies]
                if representation is not None:
                    locations.extend(unit.location for unit in representation.units)
                candidates = printed_page_candidates(locations, target.label)
                if not candidates:
                    return ReadItem(status="unavailable", gaps=("printed_page_unresolved",))
                if len(candidates) > 1:
                    return ReadItem(
                        status="ambiguous",
                        page_candidates=candidates[:20],
                        gaps=("printed_page_candidate_limit",) if len(candidates) > 20 else (),
                    )
                location = PageLocation(kind="page", physical_page=candidates[0].physical_page)
            bodies = tuple(
                body
                for body in document.bodies
                if matches_body_location(location, body)
                and (
                    not isinstance(target, LocationReadTarget)
                    or target.block_kind is None
                    or evidence_kind(body) == target.block_kind
                )
            )
        subset = bodies[:block_limit]
        lookup = (
            {body.block.block_id: body for body in document.bodies}
            if request.include_relations
            else {}
        )
        offset = target.text_offset if isinstance(target, EvidenceReadTarget) else 0
        blocks = tuple(
            block
            for body in subset
            if (block := _read_block(document, body, offset, lookup)) is not None
        )
        visuals = []
        gaps = set()
        if len(bodies) > len(subset):
            gaps.add("block_budget_exhausted")
        if any(block.next_text_offset is not None for block in blocks):
            gaps.add("text_budget_exhausted")
        if any(not block.native_structure_complete for block in blocks):
            gaps.add("native_structure_budget_exhausted")
        if any(not block.annotations_complete for block in blocks):
            gaps.add("annotation_budget_exhausted")
        if request.include_visual and representation is not None:
            block_ids = {body.block.block_id for body in subset}
            for unit in representation.units:
                if unit.representation_kind not in {"page_visual", "region_visual"}:
                    continue
                if isinstance(target, EvidenceReadTarget) or (
                    isinstance(target, LocationReadTarget) and target.block_kind is not None
                ):
                    if not block_ids.intersection(unit.canonical_block_ids):
                        continue
                elif not matches_location(location, unit.location):
                    continue
                ref = unit.content_reference
                visuals.append(
                    VisualEvidenceReference(
                        canonical_revision_id=ref.version_id,
                        representation_id=unit.representation_id,
                        location=unit.location,
                        mime_type="image/png",
                        sha256=ref.sha256,
                        size_bytes=ref.size_bytes,
                    )
                )
            if len(visuals) > 12:
                gaps.add("visual_budget_exhausted")
        if request.include_visual and not visuals:
            gaps.add("visual_unavailable")
        return ReadItem(
            status=("partial" if gaps else "ok") if blocks or visuals else "unavailable",
            blocks=blocks,
            visuals=tuple(visuals[:12]),
            gaps=tuple(sorted(gaps)),
        )

    def _cursor(self, request: BrowseRequest, context: ResearchContext, offset: int) -> str:
        position = offset.to_bytes(8, "big")
        query = canonical_json_bytes(request.model_dump(mode="json", exclude={"cursor"}))
        mac = hmac.digest(self._cursor_key, context.id.bytes + position + query, "sha256")
        return base64.urlsafe_b64encode(position + mac).decode("ascii").rstrip("=")

    def _offset(self, request: BrowseRequest, context: ResearchContext) -> int:
        if request.cursor is None:
            return 0
        try:
            data = base64.b64decode(request.cursor + "==", altchars=b"-_", validate=True)
            if len(data) != 40:
                raise ValueError("invalid cursor size")
            offset = int.from_bytes(data[:8], "big")
            if not hmac.compare_digest(request.cursor, self._cursor(request, context, offset)):
                raise ValueError("invalid cursor binding")
            return offset
        except ValueError:
            raise KnowledgeSearchFailure("knowledge_scope_invalid") from None

    async def browse(self, request: BrowseRequest, context: ResearchContext) -> BrowseResult:
        offset = self._offset(request, context)
        if request.base_id is not None and request.base_id not in context.base_ids:
            return BrowseResult(status="unavailable", coverage="unknown")
        members = tuple(
            member
            for member in context.members
            if (request.base_id is None or request.base_id == member.knowledge_base_id)
            and (request.document_id is None or request.document_id == member.document_id)
            and (
                request.table is None
                or request.table.canonical_revision_id == member.canonical_revision_id
            )
        )
        if (request.document_id is not None or request.table is not None) and not members:
            return BrowseResult(status="unavailable", coverage="unknown")
        if request.kind in {"bases", "documents"}:
            directory = await self._browse_directory(request, context, members, offset)
            return self._page(request, context, directory, offset)
        if request.kind == "table_rows":
            return await self._browse_table(request, context, members[0], offset)
        entries: list[BrowseEntry] = []
        gaps: set[str] = set()
        count = 0
        if len(members) > 128:
            gaps.add("document_budget_exhausted")
        for member in members[:128]:
            try:
                document = await self.load_document(member, location=request.location)
            except (ArtifactStoreError, OSError, ValueError):
                gaps.add("evidence_unavailable")
                continue
            if document.manifest.inventory.status != "verified":
                gaps.add("source_inventory_incomplete")
            sections: set[tuple[str, ...]] = set()
            for body in document.bodies:
                kind = evidence_kind(body)
                if request.block_kind is not None and request.block_kind != kind:
                    continue
                if request.location is not None and not matches_body_location(
                    request.location, body
                ):
                    continue
                if request.kind == "sections":
                    path = body.block.section_path
                    if not path or path in sections:
                        continue
                    sections.add(path)
                count += 1
                if request.kind != "count" and offset < count <= offset + request.page_size + 1:
                    entries.append(
                        BrowseBlock(
                            kind="block",
                            locator=document.locator(body),
                            block_kind=kind,
                            section_path=tuple(part[:256] for part in body.block.section_path[:24]),
                        )
                    )
        if request.kind == "count":
            return BrowseResult(
                status="partial" if gaps else "ok",
                coverage="partial" if gaps else "verified",
                observed_count=count,
                count_unit="canonical_evidence",
                exhausted=not gaps,
                gaps=tuple(sorted(gaps)),
            )
        return self._page(request, context, entries, offset, gaps)

    async def _browse_directory(
        self,
        request: BrowseRequest,
        context: ResearchContext,
        members: tuple[ResearchMember, ...],
        offset: int,
    ) -> list[BrowseEntry]:
        async with self._sessions() as session:
            if request.kind == "bases":
                ids = (request.base_id,) if request.base_id is not None else context.base_ids
                rows = await session.execute(
                    select(KnowledgeBase.id, KnowledgeBase.name)
                    .where(KnowledgeBase.id.in_(ids))
                    .order_by(KnowledgeBase.id)
                    .offset(offset)
                    .limit(request.page_size + 1)
                )
                return [BrowseBase(kind="base", id=key, name=name) for key, name in rows]
            document_ids = sorted(member.document_id for member in members)
            rows = await session.execute(
                select(
                    KnowledgeDocument.id,
                    KnowledgeDocument.knowledge_base_id,
                    KnowledgeDocument.display_name,
                )
                .where(
                    KnowledgeDocument.id.in_(document_ids[offset : offset + request.page_size + 1])
                )
                .order_by(KnowledgeDocument.id)
            )
            return [
                BrowseDocument(kind="document", id=key, base_id=base, name=name)
                for key, base, name in rows
            ]

    async def _browse_table(
        self, request: BrowseRequest, context: ResearchContext, member: ResearchMember, offset: int
    ) -> BrowseResult:
        assert request.table is not None
        try:
            document = await self.load_document(
                member, block_ids=frozenset({request.table.block_id})
            )
        except (ArtifactStoreError, OSError, ValueError):
            return BrowseResult(status="unavailable", coverage="unknown")
        body = next(
            (body for body in document.bodies if document.locator(body) == request.table), None
        )
        if body is None or evidence_kind(body) != "table":
            return BrowseResult(status="unavailable", coverage="unknown")
        rows = table_rows(body.block.text or "", body.block.structure, body.block.text_format)
        if rows is None:
            return BrowseResult(
                status="partial",
                coverage="unknown",
                gaps=("table_rows_unavailable",),
            )
        entries: list[BrowseEntry] = []
        gaps: set[str] = set()
        for index, cells in enumerate(
            rows[offset : offset + request.page_size + 1], start=offset + 1
        ):
            complete = len(cells) <= 128 and len(canonical_json_bytes(cells)) <= 16_000
            if not complete and len(entries) < request.page_size:
                gaps.add("table_row_budget_exhausted")
            entries.append(
                BrowseTableRow(
                    kind="table_row",
                    row_number=index,
                    cells=cells if complete else (),
                    cells_complete=complete,
                )
            )
        return self._page(request, context, entries, offset, gaps)

    def _page(
        self,
        request: BrowseRequest,
        context: ResearchContext,
        entries: list[BrowseEntry],
        offset: int,
        gaps: set[str] | None = None,
    ) -> BrowseResult:
        more = len(entries) > request.page_size
        coverage: Literal["verified", "partial"] = "partial" if gaps else "verified"
        return BrowseResult(
            status="partial" if gaps else "ok",
            entries=tuple(entries[: request.page_size]),
            next_cursor=self._cursor(request, context, offset + request.page_size)
            if more
            else None,
            exhausted=not more and not gaps,
            coverage=coverage,
            gaps=tuple(sorted(gaps or ())),
        )


def matches_body_location(location: SourceLocation, body: CanonicalBody) -> bool:
    return any(
        matches_location(location, actual) for actual in (body.location, *body.declared_locations)
    )


def _read_block(
    document: DocumentEvidence,
    body: CanonicalBody,
    offset: int,
    relations: dict[UUID, CanonicalBody],
) -> EvidenceBlock | None:
    block = body.block
    text = block.text or ""
    if offset > len(text):
        return None
    limit = min(offset + 4_000, len(text))
    native: list[JsonValue] = []
    if offset == 0:
        for item in block.structure[:32]:
            if len(canonical_json_bytes([*native, item])) > 8_000:
                break
            native.append(item)
    return EvidenceBlock(
        locator=document.locator(body),
        kind=evidence_kind(body),
        text=text[offset:limit],
        text_format=block.text_format,
        text_offset=offset,
        next_text_offset=limit if limit < len(text) else None,
        native_structure=tuple(native),
        native_structure_complete=len(native) == len(block.structure) if offset == 0 else True,
        captions=tuple(value[:1000] for value in block.captions[:12]) if offset == 0 else (),
        footnotes=tuple(value[:1000] for value in block.footnotes[:12]) if offset == 0 else (),
        annotations_complete=offset > 0
        or (
            len(block.captions) <= 12
            and len(block.footnotes) <= 12
            and all(len(value) <= 1000 for value in (*block.captions, *block.footnotes))
        ),
        relations=tuple(
            document.locator(relations[key])
            for key in (block.parent_block_id, block.previous_block_id, block.next_block_id)
            if key is not None and key in relations
        ),
        declared_locations=body.declared_locations[:32],
        declared_locations_complete=len(body.declared_locations) <= 32,
    )


def matches_location(target: SourceLocation, actual: SourceLocation) -> bool:
    if isinstance(target, PageLocation) and isinstance(actual, PageLocation):
        return (
            target.physical_page == actual.physical_page
            and (target.printed_label is None or target.printed_label == actual.printed_label)
            and (target.region is None or target.region == actual.region)
        )
    if isinstance(target, SlideLocation) and isinstance(actual, SlideLocation):
        return target.slide_number == actual.slide_number and (
            target.object_id is None or target.object_id == actual.object_id
        )
    if isinstance(target, SheetLocation) and isinstance(actual, SheetLocation):
        if target.sheet_name != actual.sheet_name:
            return False
        if target.cell_range is None:
            return True
        if actual.cell_range is None:
            return False
        return _intersect_cell_ranges(target.cell_range, actual.cell_range)
    if isinstance(target, WebLocation) and isinstance(actual, WebLocation):
        return target.fragment is None or target.fragment == actual.fragment
    if isinstance(target, ImageLocation) and isinstance(actual, ImageLocation):
        return target.region is None or target.region == actual.region
    return target == actual


def _intersect_cell_ranges(left: str, right: str) -> bool:
    try:
        x1, y1, x2, y2 = range_boundaries(left)
        a1, b1, a2, b2 = range_boundaries(right)
        return bool(max(x1, a1) <= min(x2, a2) and max(y1, b1) <= min(y2, b2))
    except (TypeError, ValueError):
        return False


def printed_page_candidates(
    locations: Iterable[SourceLocation], label: str
) -> tuple[PageLocation, ...]:
    pages = {
        location.physical_page
        for location in locations
        if isinstance(location, PageLocation) and location.printed_label == label
    }
    return tuple(
        PageLocation(kind="page", physical_page=page, printed_label=label) for page in sorted(pages)
    )


def table_rows(
    text: str, structure: tuple[JsonValue, ...], text_format: str | None
) -> tuple[tuple[str, ...], ...] | None:
    for section in structure:
        if not isinstance(section, dict) or "rows" not in section:
            continue
        rows = section["rows"]
        if isinstance(rows, list) and all(
            isinstance(row, list) and all(isinstance(cell, str) for cell in row) for row in rows
        ):
            return tuple(tuple(str(cell) for cell in row) for row in rows if isinstance(row, list))
        return None
    if text_format == "html":
        return _html_rows(text)
    if text_format == "markdown":
        return _markdown_rows(text)
    return None


def _html_rows(text: str) -> tuple[tuple[str, ...], ...] | None:
    try:
        root = html.fragment_fromstring(
            text, create_parent=True, parser=html.HTMLParser(no_network=True)
        )
    except (ValueError, etree.LxmlError):
        return None
    tables = root.xpath(".//table")
    if len(tables) != 1:
        return None
    table = tables[0]
    for element in table.xpath(".//script | .//style | .//template"):
        element.drop_tree()
    rows = []
    for row in table.xpath("./tr | ./thead/tr | ./tbody/tr | ./tfoot/tr"):
        cells = row.xpath("./th | ./td")
        if not cells or any(
            cell.get("rowspan", "1") != "1" or cell.get("colspan", "1") != "1" for cell in cells
        ):
            return None
        rows.append(tuple(cell.text_content().strip() for cell in cells))
    return tuple(rows) or None


def _markdown_rows(text: str) -> tuple[tuple[str, ...], ...] | None:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 2 or any(not line.startswith("|") or not line.endswith("|") for line in lines):
        return None
    rows = tuple(
        tuple(cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", line[1:-1]))
        for line in lines
    )
    if any(len(row) != len(rows[0]) for row in rows) or not all(
        re.fullmatch(r":?-{3,}:?", cell) for cell in rows[1]
    ):
        return None
    return (rows[0], *rows[2:])
