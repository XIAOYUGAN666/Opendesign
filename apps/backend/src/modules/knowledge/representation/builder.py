"""One deterministic consumer of immutable canonical snapshots for every writer."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from io import BytesIO
from pathlib import PurePosixPath
from typing import Literal
from uuid import UUID, uuid5

from PIL import Image, UnidentifiedImageError
from pydantic import TypeAdapter

from src.modules.knowledge.artifacts.manifest import (
    CanonicalManifest,
    GenerationArtifact,
    generation_artifact,
)
from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactReference,
    ArtifactStore,
    ArtifactStoreError,
)
from src.modules.knowledge.ingestion.compilation.contracts import DocumentProduct
from src.modules.knowledge.ingestion.compilation.evidence import SourceScope
from src.modules.knowledge.ingestion.stages.chunk import (
    KnowledgeChunk,
    KnowledgeChunker,
    chunks_jsonl,
)
from src.modules.knowledge.ingestion.stages.compile import CompilationFailed, DocumentCompiler
from src.modules.knowledge.ingestion.stages.coverage import (
    source_page_gaps,
    unverified_pdf_page_gaps,
)
from src.modules.knowledge.ingestion.stages.enrich import (
    EnrichmentFailed,
    EnrichmentReceipt,
    Transformer,
)
from src.modules.knowledge.models import CanonicalRevision, SourceRevision
from src.modules.knowledge.representation.canonical import CanonicalReader, _reference
from src.modules.knowledge.representation.pages import (
    PageRenderer,
    PageRenderingError,
    region_pixels,
)
from src.modules.knowledge.representation.types import (
    PageAsset,
    RepresentationManifest,
    RepresentationUnit,
)
from src.modules.knowledge.retrieval.contracts import PageLocation, SourceLocation, UnknownLocation
from src.modules.knowledge.retrieval.profile import (
    RepresentationProfile,
    canonical_json_bytes,
    text_payload_nfd_bytes,
)

RepresentationKind = Literal["text", "page_visual", "region_visual", "navigation"]
_PRODUCTS = TypeAdapter(tuple[DocumentProduct, ...])


def read_compilation(
    store: ArtifactStore,
    artifact: GenerationArtifact,
) -> tuple[DocumentProduct, ...]:
    if artifact.size_bytes > 100_000_000:
        raise ValueError("compilation receipt exceeds byte budget")
    with store.open_verified(_reference(artifact)) as stream:
        data = stream.read(100_000_001)
    products = _PRODUCTS.validate_json(data)
    expected = (artifact.knowledge_base_id, artifact.document_id, artifact.version_id)
    if any(
        (item.knowledge_base_id, item.document_id, item.canonical_revision_id) != expected
        for item in products
    ):
        raise ValueError("compilation receipt revision mismatch")
    return products


def read_enrichment_receipt(
    store: ArtifactStore, artifact: GenerationArtifact, canonical_id: UUID
) -> EnrichmentReceipt:
    if artifact.version_id != canonical_id or artifact.size_bytes > 100_000_000:
        raise ValueError("invalid Transformer receipt reference")
    with store.open_verified(_reference(artifact)) as stream:
        data = stream.read(100_000_001)
    result = EnrichmentReceipt.model_validate_json(data)
    if result.canonical_revision_id != canonical_id:
        raise ValueError("Transformer receipt revision mismatch")
    return result


def read_representation_metadata(data: bytes) -> RepresentationManifest:
    """Read the exact receipt without hydrating text used only by indexing."""
    if len(data) > 8_000_000:
        raise ValueError("representation manifest exceeds byte budget")
    payload = json.loads(data)
    if not isinstance(payload, dict) or not isinstance(payload.get("units"), list):
        raise ValueError("invalid representation manifest")  # noqa: TRY004 -- invalid persisted JSON is an integrity failure.
    for unit in payload["units"]:
        if not isinstance(unit, dict) or "searchable_text" in unit:
            raise ValueError("representation receipt must contain only content references")
        if unit.get("representation_kind") in {"text", "navigation"}:
            unit["searchable_text"] = ""
    # Validate the authoritative metadata contract before opening any reference.
    metadata = RepresentationManifest.model_validate(payload)
    if metadata.to_bytes() != data:
        raise ValueError("representation receipt encoding mismatch")
    return metadata


def load_representation_manifest(store: ArtifactStore, data: bytes) -> RepresentationManifest:
    """Load a bounded receipt and verify every complete indexing input."""
    metadata = read_representation_metadata(data)
    units = []
    for unit in metadata.units:
        if unit.representation_kind in {"text", "navigation"}:
            reference = unit.content_reference
            if reference.size_bytes > 8_000_000:
                raise ValueError("oversized representation text")
            with store.open_verified(_reference(reference)) as stream:
                content = stream.read(8_000_001)
            if (
                representation_input_sha256(
                    content,
                    profile=metadata.profile,
                    canonical_revision_id=metadata.canonical_revision_id,
                    kind=unit.representation_kind,
                    content_reference=reference,
                )
                != unit.input_sha256
            ):
                raise ValueError("representation text input digest mismatch")
            unit = unit.model_copy(update={"searchable_text": content.decode("utf-8")})
        units.append(unit)
    return metadata.model_copy(update={"units": tuple(units)})


def representation_input_sha256(
    data: bytes,
    *,
    profile: RepresentationProfile,
    canonical_revision_id: UUID,
    kind: RepresentationKind,
    content_reference: GenerationArtifact,
) -> str:
    """B consumers use this same framing before provider input/cache recovery.

    UTF-8 canonical JSON header (one newline), followed by exact complete file
    bytes. The scoped path binds rendering/masks/geometry for page images; the
    canonical/profile identities bind effective content and all reproduction
    settings. Text inputs are precisely ``data.decode('utf-8')``; image inputs
    are precisely ``data`` with MIME image/png and no extra text context.
    """
    if (len(data), hashlib.sha256(data).hexdigest()) != (
        content_reference.size_bytes,
        content_reference.sha256,
    ):
        raise ValueError("representation input artifact mismatch")
    visual = kind in {"page_visual", "region_visual"}
    header = canonical_json_bytes(
        {
            "canonical_revision_id": str(canonical_revision_id),
            "profile_sha256": profile.sha256,
            "representation_kind": kind,
            "task": profile.text_document_task,
            "model": profile.visual_embedding_model if visual else profile.text_embedding_model,
            "preprocessing": profile.visual_preprocessing_version
            if visual
            else profile.text_preprocessing_version,
            "render_version": profile.page_render_version if visual else None,
            "mime_type": "image/png" if visual else "text/plain; charset=utf-8",
            "content_reference": content_reference.model_dump(mode="json"),
        }
    )
    return hashlib.sha256(header + data).hexdigest()


class RepresentationBuilder:
    def __init__(
        self,
        reader: CanonicalReader,
        store: ArtifactStore,
        transformer: Transformer | None = None,
        compiler: DocumentCompiler | None = None,
    ) -> None:
        self._reader = reader
        self._store = store
        self._transformer = transformer
        self._compiler = compiler

    async def build(
        self, canonical: CanonicalRevision, profile: RepresentationProfile
    ) -> RepresentationManifest:
        manifest = await self._reader.load_manifest(canonical)
        source = await self._reader.load_source(canonical)
        # PDF rasterization, hashing, chunking and artifact I/O must not block the
        # API event loop. PDFium itself has an all-call mutex in PageRenderer.
        result = await asyncio.to_thread(self._build, manifest, source, profile)
        if manifest.enrichment is not None and manifest.enrichment.enabled:
            result = await self._enrich(manifest, result)
        if manifest.compilation is not None and manifest.compilation.templates:
            result = await self._compile(manifest, result)
        if result.enrichment or result.compilation:
            ids = _reference(manifest.source).ids
            path = PurePosixPath(f"representations/{profile.sha256}/manifest.json")
            await asyncio.to_thread(
                self._store.write_immutable, ids, path, BytesIO(result.to_bytes())
            )
        return result

    def _chunks(self, artifact: GenerationArtifact) -> tuple[KnowledgeChunk, ...]:
        with self._store.open_verified(_reference(artifact)) as stream:
            return tuple(KnowledgeChunk.model_validate_json(line) for line in stream)

    async def _compile(
        self,
        canonical: CanonicalManifest,
        result: RepresentationManifest,
    ) -> RepresentationManifest:
        plan = canonical.compilation
        if self._compiler is None or result.chunk_content is None or plan is None:
            raise CompilationFailed("Compiler unavailable")
        ids = _reference(result.chunk_content).ids
        path = PurePosixPath(f"representations/{result.profile.sha256}/compilation.json")
        reference = await asyncio.to_thread(
            self._store.recover_immutable, ids, path, max_bytes=100_000_000
        )
        if reference is None:
            chunks = await asyncio.to_thread(self._chunks, result.chunk_content)
            scope = SourceScope(
                ids.knowledge_base_id,
                ids.document_id,
                canonical.source_revision_id,
                ids.version_id,
            )
            products = await self._compiler.run(scope, chunks, plan)
            payload = canonical_json_bytes([item.model_dump(mode="json") for item in products])
            if len(payload) > 100_000_000:
                raise CompilationFailed("compilation receipt exceeds byte budget")
            record = await asyncio.to_thread(
                self._store.write_immutable, ids, path, BytesIO(payload)
            )
            reference = self._store.reference(ids, record)
        artifact = generation_artifact(reference)
        saved = await asyncio.to_thread(read_compilation, self._store, artifact)
        if tuple(item.template for item in saved) != plan.templates or any(
            item.source_revision_id != canonical.source_revision_id
            or item.compiler_version != plan.compiler_version
            for item in saved
        ):
            raise CompilationFailed("compilation receipt does not match its frozen configuration")
        return result.model_copy(
            update={
                "artifacts": (*result.artifacts, artifact),
                "compilation": artifact,
            }
        )

    async def _enrich(
        self, canonical: CanonicalManifest, result: RepresentationManifest
    ) -> RepresentationManifest:
        plan = canonical.enrichment
        if self._transformer is None or result.chunk_content is None or plan is None:
            raise EnrichmentFailed("Transformer unavailable")
        ids = _reference(result.chunk_content).ids
        root = PurePosixPath("representations") / result.profile.sha256
        path = root / "enrichment.json"
        reference = await asyncio.to_thread(
            self._store.recover_immutable, ids, path, max_bytes=100_000_000
        )
        if reference is None:
            chunks = await asyncio.to_thread(self._chunks, result.chunk_content)

            async def load_images(chunk: KnowledgeChunk) -> tuple[str, ...]:
                return await asyncio.to_thread(self._images, ids, chunk)

            receipt = await self._transformer.run(
                canonical.canonical_revision_id, chunks, plan, image_loader=load_images
            )
            record = await asyncio.to_thread(
                self._store.write_immutable,
                ids,
                path,
                BytesIO(canonical_json_bytes(receipt.model_dump(mode="json"))),
            )
            reference = self._store.reference(ids, record)
        artifact = generation_artifact(reference)
        await asyncio.to_thread(
            read_enrichment_receipt, self._store, artifact, canonical.canonical_revision_id
        )
        return result.model_copy(
            update={
                "artifacts": (*result.artifacts, artifact),
                "enrichment": artifact,
            }
        )

    def _images(self, ids: ArtifactIds, chunk: KnowledgeChunk) -> tuple[str, ...]:
        images: list[str] = []
        for asset in chunk.asset_refs:
            if asset.size_bytes > 20_000_000:
                continue
            reference = ArtifactReference(
                ids, PurePosixPath(asset.relative_path), asset.size_bytes, asset.sha256
            )
            with self._store.open_verified(reference) as stream:
                try:
                    with Image.open(stream) as image:
                        image.thumbnail((1536, 1536))
                        output = BytesIO()
                        image.convert("RGB").save(output, "JPEG", quality=82)
                except UnidentifiedImageError:
                    continue
            images.append(
                "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")
            )
            if len(images) == 4:
                break
        return tuple(images)

    def _build(
        self, canonical: CanonicalManifest, source: SourceRevision, profile: RepresentationProfile
    ) -> RepresentationManifest:
        profile = RepresentationProfile.model_validate(profile.model_dump())
        bodies = self._reader.verify_materialized(canonical)
        ids = _reference(canonical.source).ids
        if source.id != canonical.source_revision_id:
            raise ValueError("representation source identity mismatch")
        has_async_products = bool(
            (canonical.enrichment is not None and canonical.enrichment.enabled)
            or (canonical.compilation is not None and canonical.compilation.templates)
        )
        path = PurePosixPath(f"representations/{profile.sha256}/manifest.json")
        # Deterministic regeneration makes reuse verify semantics as well as each
        # whole-file hash. Immutable writes reject a corrupt/divergent old file.
        artifacts: dict[str, GenerationArtifact] = {}
        units: list[RepresentationUnit] = []
        gaps = list(canonical.inventory.gaps)
        legacy_page_gaps: tuple[str, ...] = ()
        legacy_gap_offset = 0
        all_bodies = {b.block.block_id: b for b in bodies}
        effective: dict[UUID, bool] = {}
        for body in bodies:
            chain = []
            node = body
            while node.block.block_id not in effective:
                chain.append(node)
                if not node.enabled or node.deleted or node.block.parent_block_id is None:
                    effective[node.block.block_id] = node.enabled and not node.deleted
                    break
                node = all_bodies[node.block.parent_block_id]
            state = effective[node.block.block_id]
            for child in reversed(chain):
                effective[child.block.block_id] = state
        active = tuple(b for b in bodies if effective[b.block.block_id])
        blocks = tuple(b.block for b in active)
        by_id = {b.block.block_id: b for b in active}
        for body in active:
            block = body.block
            if (block.fragment_semantics == "aggregate" and block.text is None) or (
                block.fragment_semantics == "unresolved"
                and (
                    block.parent_block_id not in by_id
                    or by_id[block.parent_block_id].block.text is None
                    or by_id[block.parent_block_id].block.fragment_semantics != "aggregate"
                )
            ):
                gaps.append(f"fragment_ownership_unavailable:{block.block_id}")
        pages: dict[int, PageAsset] = {}
        invalid_locations: set[UUID] = set()
        if canonical.chunking is None:
            chunker = KnowledgeChunker(
                canonical.canonical_revision_id,
                chunk_size=profile.chunk_budget,
                chunk_overlap=profile.chunk_overlap,
                encoding_name=profile.chunk_encoding_name,
                text_payload_byte_budget=profile.text_payload_byte_budget,
            )
        else:
            chunker = KnowledgeChunker.for_template(
                canonical.canonical_revision_id,
                canonical.chunking,
                encoding_name=profile.chunk_encoding_name,
                text_payload_byte_budget=profile.text_payload_byte_budget,
            )
            if canonical.chunking.kind == "page":
                blocks = tuple(
                    body.block.model_copy(update={"page_index": body.location.slide_number - 1})
                    if body.location.kind == "slide"
                    else body.block
                    for body in active
                )
        chunks = chunker.chunk(blocks)
        if not active:
            gaps.append("no_effective_blocks")

        def write(relative: PurePosixPath, data: bytes) -> GenerationArtifact:
            record = self._store.write_immutable(ids, relative, BytesIO(data))
            ref = generation_artifact(self._store.reference(ids, record))
            artifacts[ref.relative_path] = ref
            return ref

        def add(
            *,
            entity_id: UUID,
            entity_kind: Literal["page", "section", "block"],
            kind: RepresentationKind,
            ordinal: int,
            body_ids: tuple[UUID, ...],
            location: SourceLocation,
            parent: UUID | None,
            data: bytes,
            reference: GenerationArtifact | None = None,
            exact: dict[str, tuple[str, ...]] | None = None,
        ) -> None:
            identity = canonical_json_bytes(
                {
                    "entity_id": str(entity_id),
                    "entity_kind": entity_kind,
                    "kind": kind,
                    "ordinal": ordinal,
                    "profile": profile.sha256,
                }
            )
            representation_id = uuid5(canonical.canonical_revision_id, identity.decode())
            effective_exact: dict[str, tuple[str, ...]] = {}
            for key, values in (exact or {}).items():
                if len(key) > 128 or len(values) > 1000 or any(len(v) > 1024 for v in values):
                    gaps.append(f"exact_field_unavailable:{entity_id}:{key}")
                else:
                    effective_exact[key] = values
            if reference is None:
                suffix = "png" if kind.endswith("visual") else "txt"
                reference = write(
                    PurePosixPath(f"representations/{profile.sha256}/{representation_id}.{suffix}"),
                    data,
                )
            artifacts[reference.relative_path] = reference
            units.append(
                RepresentationUnit(
                    representation_id=representation_id,
                    entity_id=entity_id,
                    entity_kind=entity_kind,
                    representation_kind=kind,
                    canonical_block_ids=body_ids,
                    parent_entity_id=parent,
                    location=location,
                    content_reference=reference,
                    input_sha256=representation_input_sha256(
                        data,
                        profile=profile,
                        canonical_revision_id=canonical.canonical_revision_id,
                        kind=kind,
                        content_reference=reference,
                    ),
                    searchable_text=None if kind.endswith("visual") else data.decode("utf-8"),
                    exact_fields=effective_exact,
                )
            )

        def entity(address: str) -> UUID:
            return uuid5(canonical.canonical_revision_id, address)

        if source.source_mime_type == "application/pdf":
            renderer = PageRenderer(self._store, render_version=profile.page_render_version)
            prepared = renderer.prepare_pdf(source, _reference(canonical.source), ids=ids)
            inventory = prepared.pages
            invalid_locations = {
                b.block.block_id
                for b in bodies
                if b.location.kind != "page"
                or b.location.physical_page not in inventory
                or b.block.page_index != b.location.physical_page - 1
            }
            gaps.extend(
                f"page_mapping_unavailable:{block_id}" for block_id in sorted(invalid_locations)
            )
            declared = tuple(
                o.location.physical_page
                for o in canonical.inventory.objects
                if o.location.kind == "page"
            )
            if set(declared) != set(inventory):
                gaps.append("source_inventory_incomplete")
            missing = source_page_gaps(inventory, tuple(b.block for b in bodies))
            unverified = unverified_pdf_page_gaps(BytesIO(prepared.data), missing)
            if unverified != missing:
                legacy_gap_offset = len(gaps)
                legacy_page_gaps = tuple(f"source_page_missing:{page}" for page in missing)
            gaps.extend(f"source_page_missing:{page}" for page in unverified)
            removed = tuple(
                b
                for b in bodies
                if b.source_semantic_sha256 is not None
                and (not effective[b.block.block_id] or not b.source_pixels_current)
            )
            for page in inventory:
                page_bodies = tuple(
                    b.block.block_id
                    for b in active
                    if b.location.kind == "page"
                    and b.location.physical_page == page
                    and b.source_pixels_current
                )
                add(
                    entity_id=entity(f"page/{page}"),
                    entity_kind="page",
                    kind="navigation",
                    ordinal=0,
                    body_ids=page_bodies,
                    location=PageLocation(kind="page", physical_page=page),
                    parent=None,
                    data=f"Physical page {page}".encode(),
                    exact={"physical_page": (str(page),)},
                )
                affected = tuple(
                    b
                    for b in removed
                    if b.location.kind == "page" and b.location.physical_page == page
                )
                if any(b.block.block_id in invalid_locations for b in removed) or any(
                    b.location.kind != "page" or b.location.region is None for b in affected
                ):
                    gaps.append(f"page_mask_unavailable:{page}")
                    continue
                masks = tuple(
                    b.location.region
                    for b in affected
                    if b.location.kind == "page" and b.location.region is not None
                )
                try:
                    rendered = renderer.render_prepared_page(prepared, page=page, masks=masks)
                except PageRenderingError:
                    gaps.append(
                        f"page_mask_unavailable:{page}"
                        if affected
                        else f"page_render_unavailable:{page}"
                    )
                    continue
                rendered = rendered.model_copy(
                    update={"masked_block_ids": tuple(b.block.block_id for b in affected)}
                )
                pages[page] = rendered
                write(
                    PurePosixPath(f"representations/{profile.sha256}/page-{page}.json"),
                    rendered.to_bytes(),
                )
                with self._store.open_verified(_reference(rendered.reference)) as stream:
                    png = stream.read()
                add(
                    entity_id=entity(f"page/{page}"),
                    entity_kind="page",
                    kind="page_visual",
                    ordinal=0,
                    body_ids=page_bodies,
                    location=rendered.location,
                    parent=None,
                    data=png,
                    reference=rendered.reference,
                    exact={
                        "physical_page": (str(page),),
                        "printed_label": (rendered.location.printed_label,)
                        if rendered.location.kind == "page"
                        and rendered.location.printed_label is not None
                        else (),
                    },
                )
        else:
            gaps.append("page_render_unavailable")

        # Only paths observed by the normalizer/chunker define section hierarchy.
        observed_paths = {b.block.section_path for b in active} | {c.section_path for c in chunks}
        section_paths = sorted({p[:n] for p in observed_paths for n in range(1, len(p) + 1)})
        for section in section_paths:
            address = "section/" + canonical_json_bytes(section).decode()
            parent = (
                entity("section/" + canonical_json_bytes(section[:-1]).decode())
                if len(section) > 1
                else None
            )
            section_body_ids = tuple(
                dict.fromkeys(
                    block_id
                    for chunk in chunks
                    if chunk.section_path[: len(section)] == section
                    for block_id in chunk.block_ids
                )
            )
            for ordinal, text in enumerate(chunker.split_text(" > ".join(section))):
                add(
                    entity_id=entity(address),
                    entity_kind="section",
                    kind="navigation",
                    ordinal=ordinal,
                    body_ids=section_body_ids,
                    parent=parent,
                    location=UnknownLocation(kind="unknown"),
                    data=text.encode(),
                    exact={"section_path": section},
                )

        chunk_content = None
        if canonical.chunking is not None:
            chunks = tuple(
                chunk.model_copy(
                    update={
                        "source_locations": tuple(
                            dict.fromkeys(
                                by_id[block_id].location
                                for block_id in chunk.block_ids
                                if block_id not in invalid_locations
                            )
                        ),
                    }
                )
                for chunk in chunks
            )
            chunk_content = write(
                PurePosixPath(f"representations/{profile.sha256}/chunks.jsonl"),
                chunks_jsonl(chunks),
            )
        text_ordinal = 0
        for chunk in chunks:
            if not chunk.content.strip():
                continue
            related = tuple(by_id[block_id] for block_id in chunk.block_ids)
            first = related[0]
            location = (
                UnknownLocation(kind="unknown")
                if first.block.block_id in invalid_locations
                else first.location
            )
            if location.kind == "page" and any(b.location != location for b in related):
                location = PageLocation(
                    kind="page",
                    physical_page=location.physical_page,
                    printed_label=location.printed_label,
                )
            parent = None
            if chunk.section_path:
                parent = entity("section/" + canonical_json_bytes(chunk.section_path).decode())
            elif len(related) == 1 and first.block.parent_block_id in by_id:
                parent = first.block.parent_block_id
            elif location.kind == "page":
                parent = entity(f"page/{location.physical_page}")
            entity_id = (
                first.block.block_id if len(related) == 1 else entity(f"chunk/{chunk.chunk_id}")
            )
            exact = {
                "block_type": tuple(dict.fromkeys(b.block.type for b in related)),
                "section_path": chunk.section_path,
                "language": tuple(
                    dict.fromkeys(b.block.language for b in related if b.block.language)
                ),
                "math_type": tuple(
                    dict.fromkeys(b.block.math_type for b in related if b.block.math_type)
                ),
                "physical_page": tuple(
                    str(b.location.physical_page)
                    for b in related
                    if b.location.kind == "page" and b.block.block_id not in invalid_locations
                ),
            }
            # Complete table rows and formulas remain intact in canonical
            # evidence. Only their search representations need the hard cap.
            texts = (
                chunker.split_text(chunk.content)
                if text_payload_nfd_bytes(chunk.content) > profile.text_payload_byte_budget
                else (chunk.content,)
            )
            for text in texts:
                add(
                    entity_id=entity_id,
                    entity_kind="block",
                    kind="text",
                    ordinal=text_ordinal,
                    body_ids=chunk.block_ids,
                    location=location,
                    parent=parent,
                    data=text.encode(),
                    exact=exact,
                )
                text_ordinal += 1

        for body in active:
            if body.block.type not in {"image", "chart", "table", "formula", "equation"}:
                continue
            location = body.location
            if body.replacement_visual is not None or (
                source.source_mime_type != "application/pdf"
                and body.source_pixels_current
                and body.block.asset_refs
            ):
                for asset_ordinal, asset in enumerate(body.block.asset_refs):
                    try:
                        rendered_ref = PageRenderer(self._store).render_image(
                            ArtifactReference(
                                ids,
                                PurePosixPath(asset.relative_path),
                                asset.size_bytes,
                                asset.sha256,
                            )
                        )
                    except PageRenderingError:
                        gaps.append(f"region_visual_unavailable:{body.block.block_id}")
                        continue
                    with self._store.open_verified(_reference(rendered_ref)) as stream:
                        data = stream.read()
                    add(
                        entity_id=body.block.block_id,
                        entity_kind="block",
                        kind="region_visual",
                        ordinal=asset_ordinal,
                        body_ids=(body.block.block_id,),
                        location=location,
                        parent=None,
                        data=data,
                        reference=rendered_ref,
                        exact={
                            "block_type": (body.block.type,),
                            "visual_origin": (
                                "verified_replacement"
                                if body.replacement_visual is not None
                                else "verified_source_asset",
                            ),
                        },
                    )
                continue
            if not body.source_pixels_current:
                gaps.append(f"current_visual_unavailable:{body.block.block_id}")
                continue
            page_asset = pages.get(location.physical_page) if location.kind == "page" else None
            if (
                body.block.block_id in invalid_locations
                or page_asset is None
                or page_asset.transform is None
                or location.kind != "page"
                or location.region is None
            ):
                gaps.append(f"region_visual_unavailable:{body.block.block_id}")
                continue
            try:
                bbox = region_pixels(location.region, page_asset.transform)
            except PageRenderingError:
                gaps.append(f"region_visual_unavailable:{body.block.block_id}")
                continue
            with (
                self._store.open_verified(_reference(page_asset.reference)) as stream,
                Image.open(stream) as image,
            ):
                cropped = image.crop(bbox)
                try:
                    output = BytesIO()
                    cropped.save(output, format="PNG", optimize=False, compress_level=9)
                finally:
                    cropped.close()
            add(
                entity_id=body.block.block_id,
                entity_kind="block",
                kind="region_visual",
                ordinal=0,
                body_ids=(body.block.block_id,),
                location=location,
                parent=entity(f"page/{location.physical_page}"),
                data=output.getvalue(),
                exact={"block_type": (body.block.type,)},
            )

        if not units:
            gaps.append("no_effective_representations")
        write(PurePosixPath(f"representations/{profile.sha256}/profile.json"), profile.to_bytes())
        unique_gaps = tuple(dict.fromkeys(gaps))
        result = RepresentationManifest(
            canonical_revision_id=canonical.canonical_revision_id,
            source_revision_id=canonical.source_revision_id,
            profile=profile,
            units=tuple(units),
            artifacts=tuple(artifacts.values()),
            chunk_content=chunk_content,
            coverage="partial" if unique_gaps else "complete",
            coverage_gaps=unique_gaps,
        )
        if has_async_products:
            return result
        expected = result.to_bytes()
        try:
            record = self._store.write_immutable(ids, path, BytesIO(expected))
            reference = self._store.reference(ids, record)
        except ArtifactStoreError:
            if not legacy_page_gaps:
                raise
            # A previous build may have written the same receipt before saving
            # its checkpoint. Reproduce its exact bytes before accepting it.
            legacy_gaps = tuple(
                dict.fromkeys(
                    (*gaps[:legacy_gap_offset], *legacy_page_gaps, *gaps[legacy_gap_offset:])
                )
            )
            expected = result.model_copy(
                update={"coverage": "partial", "coverage_gaps": legacy_gaps}
            ).to_bytes()
            reference = ArtifactReference(
                ids, path, len(expected), hashlib.sha256(expected).hexdigest()
            )
        with self._store.open_verified(reference) as stream:
            stored = load_representation_manifest(self._store, stream.read(8_000_001))
        if stored.to_bytes() != expected:
            raise ValueError("representation manifest reuse mismatch")
        return stored
